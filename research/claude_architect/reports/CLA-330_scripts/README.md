# CLA-330 scripts: leg-selection rules for self-created shot share (catalog NBA-08)

Written 2026-12-27 (PT). Research and shadow only. Nothing in this folder places, prices, sizes or blocks a
bet. No SQLite database, no production file and no git command was touched.

## What ran and what did not

| Item | Status |
|---|---|
| `build_rows330.jq`, `stage_a_leg_rules.jq`, `stage_b_audit.jq` | **Ran**, as inline single-line `jq` (the runner refuses `jq -f`). The `.jq` files hold the program text as run |
| Analysis passes in `passes.md` | **Ran**, inline `jq`. Bodies copied verbatim; paths shortened |
| Parity re-runs | **Ran**. Each of the three programs was run again from its saved text and compared with `cmp`: `rows330.jsonl`, `shadow_cla330_2026-12-27.jsonl` and `audit_2026-12-27.json` are byte-identical |
| `tests/expected_stage_a.jsonl`, `tests/expected_stage_b.json` | **Ran**: the two stages, inline, on the synthetic fixtures |
| `leg_rules_nba08.py`, `test_leg_rules_nba08.py` | **Never executed.** `python3` is refused in this runner. Treat both as a careful draft until `python3 -m unittest test_leg_rules_nba08 -v` passes |

## Inputs

| File | Used for | Fields read |
|---|---|---|
| `../CLA-235_scripts/wf235.jsonl`, `feat235.jsonl`, `pg235.jsonl` | `rows330.jsonl` | out-of-fold rung probabilities, as-of features, box lines (games through Dec 25) |
| `../CLA-141_scripts/tot141.jsonl` | `rows330.jsonl` | closing spread (`sp`, negative = home favoured), total |
| `../CLA-145_scripts/legs145.jsonl` | real-leg passes | 9,892 Kalshi NBA legs, Dec 3–25 |
| `../CLA-305_scripts/ticket_legs_rung.jsonl` | placed protected points legs | graded through Dec 26 |
| `../CLA-088_scripts/legs_u.jsonl` | Dabble legs | graded through Dec 25 |
| `../CLA-235_scripts/fwd_dec26.jsonl`, `data/raw/nba_v2/scoreboard/2026-12-26.json` | Dec 26 forward check | graded Dec 26 legs; pre-game odds line |
| `data/real_bets/2026-12-27_D27_*.json` (28 receipts) | `d27_nba_prop_legs.jsonl` | **whitelist only**: `tag`, `stake`, `target_multiple`, and per leg `ticker`, `series`, `side`, `player`, `player_team`, `rung`, `side_ask`, `side_bid`, `model_p`, `game_key`, `start_utc`, `phase`, `injury_status`, `protected`, `favorite_side`, `leg_type` |
| `data/raw/nba_v2/scoreboard/2026-12-27.json` | today's spreads | **only** `competitions[0].odds[0].details` and the two team abbreviations. File time 00:01 PT Dec 27, before any tip |
| `../CLA-235_scripts/shadow_nba08_2026-12-27.jsonl` | today's features | feed written 14:30 UTC Dec 27 from games through Dec 25 |

No fill, payout, settlement, score or result field for a game on or after December 27 was read by any program
here. The receipts' other top-level keys (`fills`, `payout`, `order`, and so on) are not selected.

## Outputs

| File | Rows | Content |
|---|---|---|
| `rows330.jsonl` | 2,507 | one row per walk-forward player-game: tightest Kalshi-rung floor rated 85%+ (`f85`) and 90%+ (`f90`), lowest ceiling rated 90%+ NO (`c90`), team spread, and the team's primary creator (`pc`: played, games missed) |
| `p1_…` to `p8_…` | — | pass outputs listed in `passes.md` |
| `d27_nba_prop_legs.jsonl` | 1,427 | today's NBA player-prop slots on 28 tickets, pre-bet fields only |
| `shadow_cla330_2026-12-27.jsonl` | 296 | schema `cla330.rules.v1`, one row per unique leg |
| `audit_2026-12-27.json` | 1 | schema `cla330.audit.v1`: slate totals, per-player stake share, per-ticket counts |
| `tests/` | — | fixtures and expected outputs (below) |

## Exact commands

`R` is this folder's parent (`…/research/claude_architect/reports`), `D` is `…/master-betting/data`. Each
`<body>` is the one-line content of the named `.jq` file, pasted inline.

```
cat R/CLA-235_scripts/wf235.jsonl R/CLA-235_scripts/feat235.jsonl R/CLA-235_scripts/pg235.jsonl R/CLA-141_scripts/tot141.jsonl \
  | jq -n -c '<build_rows330.jq>' > R/CLA-330_scripts/rows330.jsonl

cat D/real_bets/2026-12-27_D27_*.json | jq -c '<T1 in passes.md>' > R/CLA-330_scripts/d27_nba_prop_legs.jsonl

cat D/raw/nba_v2/scoreboard/2026-12-27.json R/CLA-235_scripts/shadow_nba08_2026-12-27.jsonl R/CLA-330_scripts/d27_nba_prop_legs.jsonl \
  | jq -n -c '<stage_a_leg_rules.jq>' > R/CLA-330_scripts/shadow_cla330_2026-12-27.jsonl

cat R/CLA-330_scripts/shadow_cla330_2026-12-27.jsonl R/CLA-330_scripts/d27_nba_prop_legs.jsonl \
  | jq -n -c '<stage_b_audit.jq>' > R/CLA-330_scripts/audit_2026-12-27.json
```

Input order matters for stage A only in that the scoreboard must come first (see limit 1). The stages tell the
three inputs apart by a key: `events` (scoreboard), `schema_version` (feed), anything else (a leg). Stage B
tells shadow rows from legs by the key `schema`.

Intended Python command once the tests pass (not run):

```
python3 leg_rules_nba08.py --slate 2026-12-28 \
  --feed ../CLA-235_scripts/shadow_nba08_2026-12-28.jsonl \
  --legs candidate_legs_2026-12-28.jsonl \
  --scoreboard /workspace/master-betting/data/raw/nba_v2/scoreboard/2026-12-28.json \
  --out shadow_cla330_2026-12-28.jsonl --audit-out audit_2026-12-28.json
```

## Stage A in brief

- Spread: `details` such as `"NY -11.5"` gives the named team −11.5 and the other +11.5. Bucket: `fav8`
  (≤ −8), `dog8` (≥ +8), `close`, `na`.
- Feed join: ticker token with numerals removed, keyed with the game code. If that misses and the token ends
  in `PG`, `SG`, `SF`, `PF` or `C`, the suffix is removed and the lookup repeated.
- Primary creator of a team: highest `sc36 × min20 / 36` among feed rows with features whose
  `history.last_game_date` is within 16 days of the slate (the jq hard-codes `2026-12-11`).
- `creator_out`: that player is listed `Out` and is not the leg's player.
- `star_creator`: tier `high` and 20-game points mean ≥ 20.
- `mid`: (ask + bid) / 2 to three decimals; `p_leg` = `mid`.
- `requested_floor`: 0.90 if any ticket tag holding the leg contains `90`, else 0.85.
- Flags, in output order: `I1_PROT_REQUIRED`, `NO_FEED_ROW` or `NO_FEATURE`, `I2_PLAYER_LISTED_OUT` or
  `I2_PLAYER_LISTED_DTD`, `I3_WIDE_OR_ONE_SIDED_QUOTE`, `I4_MID_BELOW_REQUESTED_FLOOR`,
  `S1_STAR_CREATOR_AGAINST_SCRIPT`, `S2_CREATOR_OUT_TEAMMATE_AST_YES`, `S3_CREATOR_OUT_TEAMMATE_PTS_NO`,
  `S4_LOW_CREATION_30PLUS_YES`, `S5_PTS_NO_35PLUS_HIGH_CREATION_WATCH`, `V2_PLAYER_NO_CEILING`,
  `A1_MODEL_ABOVE_MID_CREATOR_OUT`.
- Every row: `p_shift` 0, `stake_delta_usd` 0, `action` `"NONE"`.

## Fixtures (`tests/`)

`fixture_scoreboard.json` (3 games: one 9.5-point favourite, one 3.5, one with no line), `fixture_feed.jsonl`
(17 rows), `fixture_legs.jsonl` (20 slots on 3 tickets, 19 unique legs). Expected outputs:
`expected_stage_a.jsonl` (19 rows) and `expected_stage_b.json`.

| Case | Fixture leg | Flags produced |
|---|---|---|
| YES on a non-protected series; Day-To-Day | Bo Wing 3pt | `I1`, `I2_…DTD` |
| Listed Out (and a star creator on a 9.5-point underdog) | Ace Old pts YES | `I2_…OUT`, `S1` |
| Questionable | Fay Quest reb | `I2_…DTD` |
| Wide quote / null bid / bid under 30c | Dan Lead / Eli Solo / Fox Cheap | `I3` |
| Mid under a 90 floor / under an 85 floor / exactly at the floor | Cal Second ast / Dee Rook / Ira Joe | `I4` / `I4` / none |
| Star creator YES on an 8+ underdog | Abe Star pts 15+ | `S1` |
| Star creator NO on an 8+ favourite, rung 35 | Ben Creator pts NO | `S1`, `S5`, `V2` |
| Creator out, teammate assists YES | Cal Second ast | `S2` |
| Creator out, mid-tier teammate points NO, model above mid | Cal Second pts NO | `I4`, `S3`, `V2`, `A1` |
| Creator out, low-tier teammate points NO | Cam Big pts NO | `V2` only |
| Creator out, model above mid on a non-points leg | Cam Big reb | `A1` |
| Low-creation 30+ YES | Al Finisher pts 30+ | `I3`, `I4`, `S4` |
| No feed row / no features | Zed Ghost / Dee Rook | `NO_FEED_ROW` / `NO_FEATURE` |
| Position-suffix retry | Ira Joe (`CCCIJOESF`) | joins, no flag |
| Second spelling of a surname | Tio Da Silva (`DDDTDASILVA`) | joins, no flag |
| Team with no spread | Eli Solo, FFF legs | `sb` = `na`, no `S1` |
| Top creator excluded by recency | Ace Old (last game Nov 20): AAA's primary creator stays Abe Star | Al Finisher ast has no `S2` |
| Leg on two tickets | Abe Star | `n_tickets` 2, `stake_riding` 6, floor 0.90 |
| Token collision | Jalen Twin / Jaylin Twin share `FFFJTWIN` | leg resolves to the later row: `NO_FEATURE` (limit 2) |

## Known limits and defects found

Items 1 to 12 do not change today's 296 rows or today's audit (checked; details under each). Item 13 does:
it changes 33 rows and all 28 ticket lines. The saved outputs were left as they were and a variant was saved
beside them.

1. **A spread line with two tokens whose second is not a number wipes earlier spreads.** In stage A,
   `($pp[1]|tonumber?) != null` yields nothing when the parse fails, and a `reduce` step that yields nothing
   resets its state to null in this jq build. Every spread read before that event is lost silently and those
   teams become `na`. Today all 12 lines parsed. A one-token line such as `EVEN` is safe. The Python port skips
   the event instead.
2. **Token collisions.** Numerals are removed from the ticker token, so two players on one team with the same
   first initial and surname share a key and the later feed row wins. Today's feed has one such pair
   (`OKCJWILLIAMS`: Jalen Williams and Jaylin Williams, both listed Out, neither with features); no leg today
   sits on it. All 296 joins were checked against the receipt's player name: 291 direct, 5 through the suffix
   retry (Dennis Schröder, Isaiah Joe, Max Strus), no wrong player, no team mismatch.
3. **The floor rule is a substring test.** Any `90` in a tag sets the floor to 0.90, so a tag such as
   `…_900X` would count. Today the tags containing `90` are the `NO90`, `YES90` and `C90` families, as
   intended. `PM_PROT` tickets carry no floor in the tag and are treated as 0.85. A leg held by tickets with
   different floors is tested against the stricter one.
4. **`V2_PLAYER_NO_CEILING` covers points, threes, assists and rebounds only.** Today's steals, blocks and
   double-double NO legs (48 unique) are not tagged.
5. **`A1_MODEL_ABOVE_MID_CREATOR_OUT` fires on any market**, not only points NO. Today's three are a threes
   NO, a rebounds YES and a rebounds NO.
6. **Injury strings.** Only `Out`, `Day-To-Day` and `Questionable` are recognised. Today's feed holds those
   and `Not listed` and nothing else; a `Doubtful` status would pass unflagged and would not set
   `creator_out`.
7. **Day-To-Day primary creators do not set `creator_out`.** Three teams today (GS, LAC, LAL).
8. **Hard-coded slate.** Stage A and B write `slate_date: "2026-12-27"` and stage A uses the cut
   `"2026-12-11"`. The port takes both from `--slate`.
9. **A ticker with fewer than three dash-separated parts stops stage A** (the token is null). The leg extract
   keeps player props only, which always have four.
10. **A player listed Out can still carry `S1`** (fixture: Ace Old). The two flags are independent.
11. **Stage B groups players by the receipt's name string** and reports NBA player props only; stake shares
    are shares of the 28 tickets' total stake, including stake that rides on other sports' legs.
12. **Text parity is not expected between jq and Python.** This jq build keeps number literals as written
    (`"rung":10.0`, `0.90`); the tests compare parsed values.
13. **The primary-creator window in stage A is not the one the backtest used.** The backtest (`rows330.jsonl`)
    takes the top creator with a feature row in the team's last 6 games. Stage A takes a 16-calendar-day cut
    (`last_game_date >= "2026-12-11"`). Today the two disagree for two teams: Jalen Johnson (ATL) and Franz
    Wagner (ORL) last played on Dec 12, and each team has played 6 games since (ATL Dec 15, 18, 20, 21, 24, 26;
    ORL Dec 15, 17, 19, 20, 22, 24), so both sit outside the backtest's window but inside the 16-day cut.
    Tyrese Haliburton (IND, last game Dec 16, 5 team games since) and Shai Gilgeous-Alexander (OKC, last game
    Dec 25) are inside both.
    Variant saved, not run in place of the original: `stage_a_leg_rules_cut1215_fixed.jq` (the same text with
    the cut moved to `"2026-12-15"`, which reproduces the 6-game window for these four teams today),
    `shadow_cla330_2026-12-27_cut1215_fixed.jsonl` (296 rows) and `audit_2026-12-27_cut1215_fixed.json`.
    Differences from the saved outputs:
    - 33 rows differ, 16 ATL and 17 ORL; no other team changes. Fields that change: `pc_name`, `pc_injury`,
      `creator_out` (33 rows each), `is_pc` (8 rows), `flags` (7 rows).
    - Primary creator becomes Nickeil Alexander-Walker (ATL) and Jalen Suggs (ORL), both not listed.
    - `creator_out` legs fall from 42 to 9 (IND 6, OKC 3).
    - All five `S2_CREATOR_OUT_TEAMMATE_AST_YES` flags go (Dyson Daniels, Kingston Flemings, Anthony Black,
      Desmond Bane, Jalen Suggs). Two of three `A1` flags go (Jalen Suggs threes NO, Wendell Carter Jr.
      rebounds NO); Ivica Zubac rebounds YES stays.
    - Audit: slate totals, tier shares and market shares are unchanged. 11 player lines change (creator-out
      players 19 to 8). All 28 ticket lines change: creator-out slots 158 to 21, S2 slots 19 (on 15 tickets)
      to 0.
    A calendar cut is only a stand-in for a count of team games. The port should count team games from the
    scoreboard files; it does not do so yet.

## Reading notes on the pass outputs

- `se` is 0 when a cell has one cluster, and tiny when every leg in the cell hit (it then reflects only the
  spread of rated probabilities). Cells affected include `f90` out_cont|high (26 of 26), `f90` low|fav8
  (31 of 31), `f90` star_creator|fav8 (51 of 51) and most of `p8_placed_prot_points.jsonl` (two dates).
- The slope standard errors in `p4_slopes_folds.jsonl` omit the C/(C−1) factor used elsewhere.
- `dfga` in the `all_rows` lines of `p1_creator_out.jsonl` is mean attempts, not a difference.
- "Primary creator out" in `rows330.jsonl` is the realised absence from the box score, not the pre-game
  injury report.
