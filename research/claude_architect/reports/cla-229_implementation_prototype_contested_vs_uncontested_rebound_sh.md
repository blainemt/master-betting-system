# CLA-229 — Implementation Prototype: Contested vs Uncontested Rebound Share (NBA-02)

**Author:** Claude Architect, Worker 6 · **Date:** 2026-12-27 (run 05:52–06:20 PT) · **Sport scope:** NBA only (the statistic has no counterpart in NFL, NHL, NCAAF or MLB; NCAAB has no priced rebounds legs on disk)
**Status:** research / shadow prototype. No production file edited, no database opened, no bet, RFQ, commit or push.
**Evidence tags:** [V] produced by a program run in this session · [R] read from an earlier report, not re-run · [U] unverified.

---

## 0. Verdict

**A working pipeline exists, ran today, and writes a shadow file the three consumers can read. It should ship as a log-only feed. Nothing in it should change a leg, a rung, a price or a stake.**

1. **What was built.** Three jq stages turn ESPN play-by-play into (A) a rebound-context row per player-game, (B) strictly-prior features for any target date, and (C) shadow rows under schema `cla229.nba02.v1`. Today's file has 424 player rows for the 12 games of the December 27 slate [V].
2. **What ran and what did not.** The jq stages ran on all 344 games on disk and on synthetic fixtures; 36 of 36 fixture assertions pass [V]. The Python port (`reb_contest_share.py`, 60 unittest cases) was **written but never executed**: `python3` is refused in this runner. It is checked only by reading; run its self-test before relying on it.
3. **The true statistic is still not on disk.** NBA Stats contested / uncontested rebound counts are absent (`data/raw/nba_tracking/` holds an archive notice) and web access is withheld. The prototype computes a play-by-play twin (each rebound classed by the miss it came from) and carries null placeholders plus a tested-on-fixture loader for the real fields.
4. **The prototype reproduces the earlier study.** Its contested-share score correlates 0.99999 with the CLA-139 value on 2,919 shared legs, and the high-share flag agrees on 2,916 of them [V].
5. **It covers every real leg.** A date-based join reaches all 3,744 Kalshi rebounds legs (Dec 3–25); CLA-139 reached 2,919. The 825 added legs had never been scored against the player flags, so they are a clean holdout [V].
6. **The player-share flags fail that holdout.** High-share legs ran 3.3 ± 1.1 points under their ask on the analysed legs and 2.8 ± 3.1 points *over* on the holdout. The guard subgroup that CLA-139 kept for a forward look went from −6.7 ± 1.6 to +8.0 ± 4.2 [V].
7. **The opponent flag is unchanged: suggestive, unproven.** YES rebounds legs against a top-tercile offensive-rebounding opponent ran 6.8 ± 3.0 points under ask across all 17 dates, but the holdout is +4.2 ± 5.2, and a rule refit on earlier dates only does not beat the ask (Brier 0.1430 → 0.1428, difference −0.0003 ± 0.0009) [V].
8. **No forward data exists yet.** No box score or graded tracker leg after December 25 is on disk, so the pre-registered forward tests have 0 of their required legs [V].
9. **One data problem needs an owner.** ESPN summaries are missing for the December 22, 23, 24 and 26 slates. 264 of the 281 rows with enough history are marked `OK_STALE` for that reason: 20 of the 24 teams playing today have no game on disk in the last 6 days [V].

**Decision:** ship the feed as shadow only (`promoted=false`, `action=NONE`, 0.0 pp, $0.00 on every row). Keep the CLA-139 forward test of the opponent flag. Recommend an early-stop rule for the guard flag (section 9).

---

## 1. Scope, inputs and limits

**Tools.** `python3`, DuckDB and `jq -f` are refused in this runner. Every number below comes from single-line inline `jq` programs. The programs are saved as `.jq` files and in `CLA-229_scripts/README.md`.

| Source | Content | Size [V] |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | ESPN summaries 2026-27: play-by-play (shot type, distance in the text, block text), box score | 344 completed games, 49 slates, Oct 20 – Dec 25 |
| `data/raw/nba_v2/scoreboard/2026-12-27.json` | Today's schedule | 12 games |
| `data/predictions/nba_2026-12-27.json` | Production forecast file (built 08:01 UTC): players, teams, injury status, projected minutes | 424 players |
| `CLA-053_scripts/nba_panel_box.jsonl` | Real Kalshi NBA legs: last pre-tip ask and bid, result | 3,744 rebounds legs with an ask, 17 dates, 239 players, 109 games |
| `CLA-139_scripts/wf139.jsonl`, `legs139.jsonl` | Out-of-fold rung ladder from the earlier walk-forward; its leg join | 15,552 rung rows, 28 dates; 2,919 legs |
| `CLA-102_scripts/prot_yes_joined.jsonl` | Placed *PROT YES legs, Dec 21–25 | 189 rebounds legs (1 void) |

**Limits that bound every claim.**
- One partial season. 28 box-panel dates, 17 real-leg dates. With 17 date clusters a z of 2 is weak evidence.
- About 40 contrasts were computed in this session with no multiplicity correction.
- The twin is not the tracking statistic. NBA tracking calls a rebound contested when an opponent is within 3.5 feet [U]; the twin only knows where the miss came from.
- Real-leg rows are tracked quotes, many rungs per player-game sharing one outcome. Only clustered errors mean anything.
- The box-panel ladder (`p0`) is CLA-139's out-of-fold model. I attached this prototype's flags to it; I did not refit it.

---

## 2. Feature definitions

### 2.1 Stage A — rebound context

For each play whose type text contains "Rebound" and has a credited player: side is `d` if the type text contains "Defensive", else `o`. The context is taken from the most recent earlier play with `shootingPlay == true` and `scoringPlay != true` (a miss). The stored miss is cleared after each credited rebound. Team rebounds (no participant) are ignored and do not clear it.

| Order | Condition on the stored miss | Code | Twin class for a defensive rebound |
|---|---|---|---|
| 1 | none stored | `u` | uncontested-like |
| 2 | type text contains "Free Throw" | `f` | uncontested-like |
| 3 | play text contains "blocks" | `b` | contested-like |
| 4 | `pointsAttempted == 3` | `3` | uncontested-like |
| 5 | distance parsed from `(\d+)-foot` is 10 or more | `j` | uncontested-like |
| 6 | distance under 10 | `p` | contested-like |
| 7 | no distance, type matches `Layup|Dunk|Tip|Hook|Finger Roll|Putback|Alley` | `p` | contested-like |
| 8 | otherwise | `j` | uncontested-like |

Every offensive rebound is contested-like. `os` counts offensive rebounds of the player's own miss.

Check on real data [V]: twin rebounds sum to 29,952 against 29,951 in the box scores. Defensive counts equal the box on 7,544 of 7,578 player-games (99.55%), offensive on 7,553 (99.67%).

### 2.2 Stage B — as-of sums

**Slate date** = calendar date of (tip time in UTC minus 10 hours). A 02:00 UTC tip belongs to the previous day's slate. 6,104 of 7,578 rows have a UTC day different from their slate [V].

**As-of rule.** A row dated on slate *S* uses only games on slates strictly earlier than *S*. Targets never update the state. This differs from CLA-139, which compared UTC days and so could not use the previous night's late games; the two versions agree to r = 0.99999.

Per player, season to date before *S*: `n` rebounds, `O` offensive, `D` defensive, `cd = dp + db` (defensive rebounds of paint misses and blocked shots), `cl = O + cd`, `n10` / `cl10` over the last 10 games, mean minutes, rebounds per 36.

Per position (ESPN G / F / C), pooled over all players before *S*: `m_csh = cl / n`, `m_orsh = O / n`, `m_cdsh = cd / D`.

| Field | Formula |
|---|---|
| `ctw_share_raw` | `cl / n` |
| `unc_share_raw` | `1 − cl / n` |
| `ctw_z10` | `((cl + 40·m_csh) / (n + 40) − m_csh) × 10` |
| `orsh_z10` | `((O + 40·m_orsh) / (n + 40) − m_orsh) × 10` |
| `cdsh_z10` | `((cd + 30·m_cdsh) / (D + 30) − m_cdsh) × 10` |
| `opp_orb_asof` | opponent's player-credited offensive rebounds ÷ (those + its opponents' defensive rebounds), over the opponent's earlier games; null under 5 games |
| `team_drb_asof` | own team's defensive rebounds ÷ (those + opponents' offensive rebounds); null under 5 games |
| `lg_orb_asof` | league offensive-rebound rate on earlier slates |

Position means before today's slate [V]: `m_csh` C 0.5101, F 0.4725, G 0.4243. League offensive-rebound rate 0.2728.

### 2.3 Stage C — status and flags

Thresholds are the CLA-139 values, frozen there on rows dated before December 3 and stored at four decimals.

| Status | Rule |
|---|---|
| `NO_HISTORY` | no earlier game on disk |
| `THIN_SAMPLE` | fewer than 8 earlier games or fewer than 20 earlier rebounds |
| `OK_STALE` | otherwise, if the player's or the opponent's last on-disk game is more than 3 days before the slate |
| `OK` | otherwise |

| Flag | Rule | Note |
|---|---|---|
| `CTW_HI` | `ctw_z10 ≥ 0.156`, status `OK` or `OK_STALE` | player flags are suppressed on thin rows |
| `CTW_LO` | `ctw_z10 < −0.231`, same statuses | |
| `GUARD_CTW_HI` | `CTW_HI` and position G | |
| `OPP_CRASH` | `opp_orb_asof ≥ 0.2936` | opponent-level, set on any status |
| `OPP_SOFT` | `opp_orb_asof < 0.256` | |
| `STALE_PLAYER_WINDOW`, `STALE_OPP_WINDOW` | last on-disk game more than 3 days old | |
| `TEAM_CHANGED` | forecast team differs from the team of the player's last on-disk game | |
| `POS_DEFAULTED` | no on-disk game, position set to F | |
| `LISTED_OUT` | forecast injury status is Out | |

Flags are evaluated on unrounded values; the row stores values rounded to four decimals.

---

## 3. The prototype

All files are in `research/claude_architect/reports/CLA-229_scripts/`.

```
ESPN summaries ──stage_a_context.jq──► stage_a_pg.jsonl (7,578 player-games)
scoreboard + forecast file ──────────► targets_<slate>.jsonl (424)
           both ──stage_b_asof.jq────► stage_b_asof.jsonl (history rows + targets)
                  stage_c_shadow.jq──► shadow_nba02_<slate>.jsonl (cla229.nba02.v1)
```

| Component | Ran here? | Check |
|---|---|---|
| Stage A, B, C jq programs on real data | Yes | golden values in the scripts README |
| Same programs on synthetic fixtures | Yes | 36 of 36 assertions (`tests/assertions.jq`) |
| Backtest passes (sections 6.1–6.5) | Yes | programs and filters in the README |
| `reb_contest_share.py` (stages, validator, target builder, exact-tier loader) | **No** | `--selftest` compares with the jq goldens |
| `test_reb_contest_share.py` (60 cases) | **No** | |
| Exact tier on real NBA Stats data | **No** | no data; fixture only, inside the unexecuted Python tests |

Core logic (the same in jq and in the port):

```
rows = sort_stable(stage_a_rows + targets, key=slate)
state = {players: {}, positions: {}, teams: {}, league: {}}
for slate_group in group_by_slate(rows):
    for r in slate_group:                       # history rows and targets alike
        emit(features(r, state))                # state holds earlier slates only
    for r in slate_group if r is not a target:  # update after the whole slate is emitted
        state.players[r.id]   += r.counts
        state.positions[r.pos] += r.counts
    for each game with both teams present:
        state.teams[t] += own O, D and opponent O, D;  state.league += O, opponent D
```

Python entry point, once Python is available:

```
python3 research/claude_architect/reports/CLA-229_scripts/reb_contest_share.py --selftest
python3 research/claude_architect/reports/CLA-229_scripts/reb_contest_share.py \
  --summaries 'data/raw/nba_v2/summary/*.json' \
  --scoreboard data/raw/nba_v2/scoreboard/2026-12-27.json \
  --predictions data/predictions/nba_2026-12-27.json \
  --out research/claude_architect/reports/CLA-229_scripts/shadow_nba02_2026-12-27.py.jsonl
```

The script refuses an output path outside `research/claude_architect/reports/` and calls `validate_row` on every row before writing.

---

## 4. Unit tests

### 4.1 Fixtures

| Fixture | Content | Purpose |
|---|---|---|
| `tests/fixture_summary.json` | One synthetic game, 23 plays, tip 00:30 UTC | one play per classification branch; team rebound; rebound with no stored miss; own-miss offensive rebound; a did-not-play row and a zero-minute row |
| `tests/fixture_stage_a_rows.jsonl` | 12 games AAA vs BBB with constant per-game counts (51 rows) | every expected value can be derived by hand |
| `tests/fixture_targets.jsonl` | 6 targets on the next slate | guard high, centre high, guard low, centre low and listed Out, a traded 3-game player, an unknown player |

### 4.2 Assertions executed against the jq pipeline [V]

36 of 36 pass. Examples with the hand-derived expectation:

| Test | Expectation |
|---|---|
| A5 team rebound ignored | a 12-foot miss, a team rebound, then a missed three: the next player rebound is classed `d3` |
| A7 layup without distance | classed `p`; the shooter's own offensive rebound also counts in `os` |
| A10 slate | tip `2026-11-02T00:30Z` → slate `2026-11-01` |
| B2 strictly prior | third game sees `gms, n, O, D, cd, cl = 2, 8, 2, 6, 2, 4` |
| B3 opponent minimum | opponent rate null at 2 earlier games, 0.125 at 5 |
| B5 guard high | `ctw_z10 = ((24 + 40·2/7) / 88 − 2/7) × 10 = 1.168831`; `orsh_z10 = 0.584416`; `cdsh_z10 = 0.909091` |
| B8 last-ten window | 12 games: `n = 48`, `n10 = 40`, `cl10 = 20` |
| B13 targets do not update state | 6 target rows, 51 history rows, sums unchanged |
| C5 thin sample | 3-game traded player: status `THIN_SAMPLE`, flags `OPP_CRASH, STALE_PLAYER_WINDOW, TEAM_CHANGED`, no player flag |
| C7 join keys | "Pat O'Neal-One Jr." on AAA → `player_key` `pat oneal one`, Kalshi prefix `AAAPONEALONE` |
| C8 inert fields | every row: `promoted=false`, `action=NONE`, 0 adjustment, 0 dollars, 31 keys, 21 feature keys |

### 4.3 Python test file (not executed)

60 cases: the 36 above restated; equality with the three jq golden files; a same-slate leak test (a 50-rebound history row dated on the target slate must not change the target's sums); the rounded-cut test (0.29359 stores as 0.2936 and must not raise `OPP_CRASH`); five real ticker prefixes; nine validator rejections (`promoted=true`, `action=VETO`, non-zero adjustment, non-zero dollars, `sport=SOCCER`, unknown flag, extra key, an exact field on a twin row, a player flag on a thin row); four exact-tier cases; parity with `stage_a_pg.jsonl` on a real game and validation of all 424 rows of today's file.

---

## 5. Shadow-output schema `cla229.nba02.v1`

One JSON object per line, one row per player per scheduled game, 31 keys in fixed order.

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `cla229.nba02.v1` |
| `generated_at_utc` | string | build time |
| `sport` | string | always `NBA` |
| `slate_date`, `espn_event_id`, `tip_utc` | string | schedule |
| `team`, `opponent`, `home_away` | string | ESPN codes (`GS`, `NY`, `SA`, `UTAH`, `NO`, `WSH`) |
| `kalshi_teams` | string | away + home in Kalshi codes (`WASCLE`), as in the ticker's game segment |
| `player_id`, `player_name` | string | ESPN athlete id and display name |
| `player_key` | string | lower case; periods and apostrophes removed; hyphen to space; `jr/sr/ii/iii/iv` dropped. Equals the Dabble builder's `norm()` except that accents are not stripped |
| `kalshi_player_prefix` | string | Kalshi team + first initial + surname, upper case (`CLEEMOBLEY`); the ticker's player segment is this plus the jersey number |
| `position` | string | ESPN G / F / C |
| `tier` | string | `pbp_twin`, `tracking_exact` or `none` |
| `status` | string | section 2.3 |
| `asof_last_player_slate`, `asof_last_opp_slate`, `days_since_player_game`, `days_since_opp_game`, `games_prior` | string / int | freshness of each input |
| `features` | object, 21 keys | section 2.2 fields; the three `*_exact` keys are null unless `tier = tracking_exact` |
| `context` | object | `injury_status`, `projected_minutes`, `forecast_generated` copied from the forecast file |
| `flags` | list | section 2.3 |
| `applies_to` | list | `KXNBAREB`, `KXNBAREBPROT`, `KXNBAPRA` and five Dabble rebound markets |
| `promoted` | bool | always `false` |
| `action` | string | always `NONE` |
| `leg_adjust_pp` | float | always `0.0` |
| `max_stake_change_usd` | float | always `0.0` (dollars) |
| `notes` | string | plain-language caveat |

Sample row from today's file (features abridged):

```json
{"schema_version": "cla229.nba02.v1", "generated_at_utc": "2026-12-27T14:04:58Z", "sport": "NBA",
 "slate_date": "2026-12-27", "espn_event_id": "401910196", "tip_utc": "2026-12-27T23:00Z",
 "team": "CLE", "opponent": "WSH", "home_away": "home", "kalshi_teams": "WASCLE",
 "player_id": "4432158", "player_name": "Evan Mobley", "player_key": "evan mobley",
 "kalshi_player_prefix": "CLEEMOBLEY", "position": "C", "tier": "pbp_twin", "status": "OK_STALE",
 "asof_last_player_slate": "2026-12-21", "days_since_player_game": 6, "games_prior": 19,
 "features": {"n_reb_prior": 151, "oreb_prior": 38, "dreb_prior": 113, "ctw_share_raw": 0.4238,
              "unc_share_raw": 0.5762, "pos_mean_asof": 0.5101, "ctw_z10": -0.6819,
              "opp_orb_asof": 0.242, "lg_orb_asof": 0.2728, "reb_contest_pct_exact": null, "...": "..."},
 "context": {"injury_status": "Not listed", "projected_minutes": 32.7388},
 "flags": ["CTW_LO", "OPP_SOFT", "STALE_PLAYER_WINDOW", "STALE_OPP_WINDOW"],
 "promoted": false, "action": "NONE", "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0}
```

**Today's file [V]:** 424 rows, 12 games, 24 teams, no duplicate (game, player), no tip before the build time, no non-inert field.

| Status | Rows | | Flag | Rows |
|---|---:|---|---|---:|
| `OK` | 17 | | `CTW_HI` | 103 |
| `OK_STALE` | 264 | | `CTW_LO` | 98 |
| `THIN_SAMPLE` | 111 | | `GUARD_CTW_HI` | 48 |
| `NO_HISTORY` | 32 | | `OPP_CRASH` | 90 |
| | | | `OPP_SOFT` | 140 |
| | | | `LISTED_OUT` | 72 |
| | | | `STALE_PLAYER_WINDOW` / `STALE_OPP_WINDOW` | 353 / 354 |
| | | | `TEAM_CHANGED` / `POS_DEFAULTED` | 2 / 32 |

`OPP_CRASH` is set for the players of five teams: Detroit (opponent Portland, rate 0.2950), Golden State (Minnesota, 0.3063), the Lakers (Memphis, 0.3065), Miami (Charlotte, 0.3343) and Oklahoma City (Houston, 0.3215). Highest contested-like scores: Diabate, LaRavia, Kalkbrenner, Kornet, Sharpe. Lowest: Reid, Towns, Durant, James. These are the same names CLA-139 listed [R].

The stale count is a data gap, not a design choice (section 0, point 9).

### 5.1 How each consumer reads it

Line numbers refer to the working tree as read between 06:00 and 06:10 PT on December 27.

| Consumer | Join | Contract while `promoted=false` |
|---|---|---|
| **Pre-bet audit** (`research/preflight/prebet_audit.py`) | Match the game by `kalshi_teams` against the ticker's game segment after the 7-character date. Match the player when the ticker's third segment starts with `kalshi_player_prefix`. `KXNBAREB` is in `PLAYER_PROP_SERIES` (lines 92–93); the `PROT` suffix is recognised by `is_prot_leg` (line 232). | Copy `tier`, `status`, `flags`, `ctw_z10` and `opp_orb_asof` into the receipt as context for rebounds and PRA legs. Do not change the leg's status. A missing or stale file is not a reason to mark a leg unverified; the feed is optional. |
| **Kalshi parlay builder** | same two keys | Copy `flags` into the ticket's leg metadata for the post-mortem. No change to the leg set, rung, price or multiplier. Protected Picks stays on and every YES player prop stays a *PROT ticker; the schema has no field that could say otherwise. |
| **Dabble 16-leg builder** (`research/dabble_tracking/build_dabble16_v2.py`) | `player_key` against `norm(player)` (line 126) plus team; NBA rebounds markets are listed at lines 84–87 | Log flags only. `N_LEGS = 16` (line 79) is never changed by this feed. |
| **Post-mortem** | ticker, or `espn_event_id` + `player_id` | Record the row's flags beside each settled rebounds leg. This log is the sample for the forward tests in section 9. |

Join-key evidence [V]: the prefix rule matched the ticker of all 243 distinct players in the real-leg panel (242 before a fix for hyphenated first names; Karl-Anthony Towns is `NYKKTOWNS32`). The team-code map was derived from 40 real game segments. No player name on today's slate contains a non-ASCII character.

I did not trace the builders' own leg loaders. The keys above are the ones the tickers and `norm()` imply; builder-side wiring is a ticket (section 10), not a verified fact.

**Interaction with the placement gate.** `research/live_snipe/preplacement_gate.py` still restricts `KXNBAREB` NO legs to rung 16+ with ask and model probability of 0.92 or more (lines 3561–3563) and to one ticket per slate (line 3551). This feed neither loosens nor tightens that.

---

## 6. Walk-forward backtest of the prototype's flags

**Design.** Every feature is built by stage B from slates strictly before the leg's slate. Thresholds were frozen in CLA-139 on rows dated before December 3. Two outcome sets are scored: (a) the CLA-139 out-of-fold rung ladder on box scores, where "hit" is the realised rung outcome and the comparison is the ladder's own prediction; (b) real Kalshi legs, where the comparison is the last pre-tip ask. Standard errors are clustered by slate date unless stated.

### 6.1 Parity with CLA-139 [V]

| Check | Result |
|---|---|
| `ctw_z10` vs CLA-139 on 2,919 shared legs | r = 0.99999, mean absolute difference 0.0006 |
| `CTW_HI` / `CTW_LO` agreement on those legs | 2,916 / 2,915 of 2,919 |
| `ctw_z10` vs CLA-139 on 15,552 box rung rows | r = 0.99988, flag agreement 99.84% |
| Real legs joined | 3,744 of 3,744 (CLA-139: 2,919) |

### 6.2 Box panel: hit rate, calibration, Brier [V]

Ladder rows at a predicted 90% or more, 28 slate dates (Nov 11 – Dec 25).

| Class | Rows | Player-games | Hit | Predicted | Hit − predicted | Brier |
|---|---:|---:|---:|---:|---:|---:|
| YES floors 90%+ | 1,404 | 1,005 | 95.80% | 95.17% | +0.63 ± 0.66 | 0.0397 |
| NO ceilings 90%+ | 8,682 | 3,292 | 96.96% | 96.85% | +0.11 ± 0.23 | 0.0287 |
| Star floors (28+ minutes, starter) | 888 | 597 | 96.62% | 95.48% | +1.14 ± 0.65 | 0.0322 |

Calibration by predicted band:

| Band | YES rows | Hit | Predicted | Brier | NO rows | Hit | Predicted | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.90–0.93 | 398 | 92.71% | 91.48% | 0.0681 | 1,101 | 92.01% | 91.59% | 0.0735 |
| 0.93–0.96 | 388 | 94.33% | 94.49% | 0.0532 | 1,639 | 94.20% | 94.65% | 0.0544 |
| 0.96–0.98 | 334 | 98.80% | 97.11% | 0.0122 | 1,923 | 97.04% | 97.09% | 0.0287 |
| 0.98+ | 284 | 98.59% | 98.98% | 0.0138 | 4,019 | 99.40% | 99.07% | 0.0059 |

By prototype flag:

| Class | Flag | Rows | Hit | Predicted | Hit − predicted | Brier |
|---|---|---:|---:|---:|---:|---:|
| YES floors | `CTW_HI` | 458 | 94.10% | 95.18% | −1.07 ± 1.23 | 0.0549 |
| | neither | 466 | 96.78% | 95.39% | +1.39 ± 0.97 | 0.0307 |
| | `CTW_LO` | 480 | 96.46% | 94.95% | +1.51 ± 0.78 | 0.0340 |
| NO ceilings | `CTW_HI` | 3,243 | 96.79% | 96.85% | −0.05 ± 0.41 | 0.0300 |
| | neither | 2,648 | 96.98% | 96.82% | +0.16 ± 0.40 | 0.0286 |
| | `CTW_LO` | 2,791 | 97.13% | 96.88% | +0.26 ± 0.41 | 0.0272 |
| YES floors | `OPP_CRASH` | 337 | 93.18% | 95.05% | −1.87 ± 1.18 | 0.0628 |
| | not `OPP_CRASH` | 1,067 | 96.63% | 95.21% | +1.42 ± 0.64 | 0.0324 |
| | `OPP_SOFT` | 435 | 96.55% | 95.37% | +1.18 ± 0.97 | 0.0328 |
| Star floors | `OPP_CRASH` | 202 | 96.04% | 95.34% | +0.70 ± 1.71 | 0.0377 |
| | not `OPP_CRASH` | 686 | 96.79% | 95.53% | +1.27 ± 0.73 | 0.0307 |
| NO ceilings | `OPP_CRASH` | 2,132 | 96.95% | 96.82% | +0.13 ± 0.48 | 0.0288 |
| | not `OPP_CRASH` | 6,550 | 96.96% | 96.86% | +0.10 ± 0.32 | 0.0286 |

**Reading.**
- On 90%+ YES floors the opponent flag marks a gap of about 3.3 points (−1.87 against +1.42). It has the same sign before December 3 (−1.98 on 155 rows against +1.18) and after (−1.79 on 182 rows against +1.53).
- On star floors the gap is 0.6 points with an error near 1.9. The flag says nothing about protected star floors.
- On NO ceilings neither flag moves anything.
- The player-share flag's 2.5-point spread on YES floors is within noise and is contradicted on real legs (6.3).

### 6.3 Real Kalshi rebounds legs against the ask [V]

**Baseline calibration of the ask** (17 dates, December 3–25):

| Set | Legs | Hit | Mean ask | Hit − ask | Brier at ask |
|---|---:|---:|---:|---:|---:|
| All | 3,744 | 82.67% | 83.45% | −0.78 ± 0.74 | 0.1367 |
| YES | 1,534 | 81.55% | 83.31% | −1.75 ± 0.81 | 0.1430 |
| NO | 2,210 | 83.44% | 83.55% | −0.11 ± 1.07 | 0.1322 |
| YES, ask 90%+ | 451 | 92.02% | 92.62% | −0.61 ± 0.59 | 0.0738 |
| NO, ask 90%+ | 715 | 92.73% | 93.95% | −1.22 ± 1.33 | 0.0685 |

| Ask band | Legs | Hit | Mean ask | Hit − ask | Brier |
|---|---:|---:|---:|---:|---:|
| 0.50–0.70 | 199 | 62.81% | 64.38% | −1.56 ± 4.20 | 0.2350 |
| 0.70–0.80 | 1,067 | 75.35% | 74.67% | +0.68 ± 1.70 | 0.1860 |
| 0.80–0.90 | 1,304 | 83.05% | 84.85% | −1.80 ± 1.04 | 0.1394 |
| 0.90–0.95 | 773 | 92.24% | 91.86% | +0.38 ± 0.88 | 0.0717 |
| 0.95+ | 393 | 92.88% | 96.52% | −3.65 ± 1.51 | 0.0682 |

The 95c+ band under-hits by 3.7 points. That is a property of the price, independent of this feature, and matches earlier findings that the highest-priced legs are the least efficient [R].

**Player-share flags** (legs with 8+ earlier games; flagged minus unflagged in hit − ask):

| Flag | Set | Flagged legs | Flagged hit / ask | Unflagged hit / ask | Difference |
|---|---|---:|---|---|---:|
| `CTW_HI` | analysed in CLA-139 (15 dates) | 977 | 80.45% / 83.11% | 84.19% / 83.57% | −3.29 ± 1.13 |
| `CTW_HI` | **holdout** (713 legs, 3 dates, 178 players) | 238 | 82.35% / 82.85% | 80.84% / 84.11% | **+2.77 ± 3.12** (player-clustered) |
| `CTW_HI` | all 17 dates | 1,215 | 80.82% / 83.06% | 83.53% / 83.67% | −2.10 ± 1.50 |
| `CTW_HI` | all, ask 90%+ | 374 | 91.44% / 93.38% | 92.94% / 93.46% | −1.41 ± 0.81 |
| `CTW_LO` | all 17 dates | 1,253 | 84.68% / 84.01% | 81.55% / 83.18% | +2.31 ± 1.02 |
| `GUARD_CTW_HI` | analysed | 416 | 79.33% / 84.37% | 86.45% / 84.76% | −6.73 ± 1.63 |
| `GUARD_CTW_HI` | **holdout** (322 guard legs, 85 players) | 88 | 86.36% / 82.98% | 80.34% / 84.96% | **+8.01 ± 4.16** (player-clustered) |
| `GUARD_CTW_HI` | all 17 dates | 504 | 80.56% / 84.13% | 85.18% / 84.80% | −3.95 ± 2.72 |

Finer bands over all dates (hit − ask): score below −0.231: +0.67 ± 0.92 (1,253 legs); −0.231 to 0.156: −1.01 ± 1.62 (1,164); 0.156 to 0.442: −2.66 ± 1.59 (619); 0.442 and above: −1.80 ± 1.40 (596). The top band is no worse than the one below it.

**Reading.** The analysed-panel gaps reproduce CLA-139 to the decimal. On legs never scored before, both reverse sign. The holdout is three dates (December 22, 23, 25) and 70% of it is one slate, so it does not prove the flag is wrong; it does remove the reason CLA-139 gave for watching the guard subgroup.

**Opponent flag on YES legs:**

| Set | Flagged legs | Flagged hit / ask | Unflagged legs | Unflagged hit / ask | Difference |
|---|---:|---|---:|---|---:|
| Analysed in CLA-139 | 253 | 73.91% / 82.87% | 944 | 84.11% / 83.32% | −9.74 ± 3.27 |
| Holdout | 63 | 84.13% / 84.14% | 274 | 79.20% / 83.46% | +4.24 ± 5.23 |
| All 17 dates | 316 | 75.95% / 83.12% | 1,218 | 83.00% / 83.35% | −6.83 ± 3.00 |
| All, quote width under 5c | 276 | 78.62% / 82.91% | 1,155 | 82.94% / 83.44% | −3.79 ± 3.04 |
| All, ask 90%+ | 95 | 83.16% / 92.42% | 356 | 94.38% / 92.68% | −10.97 ± 3.71 |
| … analysed, ask 90%+ | 75 | 81.33% / 92.20% | 270 | 93.70% / 92.59% | −11.98 ± 4.48 |
| … holdout, ask 90%+ | 20 | 90.00% / 93.25% | 86 | 96.51% / 92.94% | −6.82 ± 3.90 |
| NO legs, all dates | 468 | 83.97% / 84.55% | 1,742 | 83.30% / 83.28% | −0.60 ± 2.98 |

- The all-date gap has an error of 2.1 clustered by opponent (30 opponents) and 3.0 by game (109 games).
- Dose-response on YES legs (hit − ask): opponent rate under 0.256: +1.41 ± 1.65 (458 legs); 0.256 to 0.2936: −1.40 ± 1.10 (760); 0.2936 and above: −7.17 ± 2.81 (316).
- By opponent: 8 of 10 flagged opponents are negative, and 6 of the 7 with 15 or more legs (Boston, Charlotte, Houston, Memphis, Minnesota, Toronto negative; Portland positive). By date: 9 of 13 negative.
- Restricting to quotes narrower than 5c nearly halves the gap, so part of it sits in wide quotes whose asks overstate the hit rate [R].

These numbers match CLA-139 (−10.0 ± 3.3 analysed, +4.2 ± 5.2 holdout, −7.0 ± 3.0 overall) to within six legs moved by the slate-date rule. The only new line is the 90%+ split: the holdout there is negative, on 20 flagged legs with 2 misses.

### 6.4 Does a rule built only from earlier dates beat the ask? [V]

For each leg date, flagged legs get `logit(p) = logit(ask) + shift`, where the shift is `logit((hits + 2) / (n + 4)) − logit(mean ask)` over flagged legs on **earlier dates only** (zero until 20 exist). Unflagged legs keep the ask.

| Rule | Legs scored | Brier at ask | Brier with rule | Difference | Flagged legs with a shift | Their hit / ask / rule |
|---|---:|---:|---:|---:|---:|---|
| `OPP_CRASH` on YES | 1,534 | 0.1430 | 0.1428 | −0.0003 ± 0.0009 | 281 (11 dates) | 75.80% / 83.31% / 77.09% |
| `OPP_CRASH` on YES, ask 90%+ | 451 | 0.0738 | 0.0740 | +0.0002 ± 0.0010 | 69 (8 dates) | 84.06% / 92.54% / 80.17% |
| `CTW_HI`, both sides | 3,632 | 0.1370 | 0.1372 | +0.0002 ± 0.0003 | 1,169 (16 dates) | 81.01% / 83.07% / 79.14% |
| `GUARD_CTW_HI` | 1,631 | 0.1304 | 0.1303 | −0.0001 ± 0.0006 | 477 (16 dates) | 80.50% / 84.14% / 78.84% |

No rule improves on the ask by more than a third of its own standard error. The player-share rule and the 90%+ opponent rule overshoot (they predict lower than the legs hit). **None is fit to act on.**

### 6.5 Placed *PROT rebounds YES legs [V]

188 graded legs placed December 21–25 (one void removed); 169 join to prototype features (CLA-139 joined 94). Four dates, so errors are plain binomial and should be read as optimistic.

| Set | Legs | Hits | Hit | Mean ask | Hit − ask |
|---|---:|---:|---:|---:|---:|
| All joined | 169 | 152 | 89.94% | 89.94% | 0.0 ± 2.3 |
| `OPP_CRASH` | 35 | 30 | 85.71% | 89.72% | −4.0 ± 5.9 |
| not `OPP_CRASH` | 134 | 122 | 91.04% | 90.00% | +1.0 ± 2.5 |
| `CTW_HI` (32 players) | 50 | 43 | 86.00% | 89.62% | −3.6 ± 4.9 |
| neither player flag | 55 | 50 | 90.91% | 89.74% | +1.2 ± 3.9 |
| `CTW_LO` | 60 | 56 | 93.33% | 90.61% | +2.7 ± 3.2 |
| Ask 96c+ | 28 | 28 | 100.0% | 97.35% | +2.7 |
| Ask 90–96c | 74 | 66 | 89.19% | 92.37% | −3.2 ± 3.6 |
| Ask under 90c | 67 | 58 | 86.57% | 84.16% | +2.4 ± 4.2 |

Both flags point the same way as on tracked legs and neither is distinguishable from zero. The clearest pattern in this table is the price band, which earlier work already found: placed *PROT rebounds floors at 96c and above went 28 for 28, and the 90–96c band under-hit [R].

### 6.6 What this adds to CLA-139

| Question | CLA-139 | This brief |
|---|---|---|
| Can the feature be built for any date without a panel join? | No (joined through a panel that lacked 8 dates) | Yes; all 3,744 legs and today's 424 players |
| Player-share flag out of sample | not tested (holdout used only for the opponent flag) | +2.8 ± 3.1 on 238 flagged holdout legs; guards +8.0 ± 4.2 |
| Opponent flag at 90%+ on the holdout | not split | −6.8 ± 3.9 on 20 flagged legs |
| Placed *PROT legs joined | 94 | 169 |
| Forward legs after December 25 | none | none |

---

## 7. What this means for each priority

| Priority | Finding |
|---|---|
| **Protected star floors** | No usable signal. On star floors the opponent flag's gap is 0.6 ± 1.9 points on the box panel; on placed *PROT legs it is −4.0 ± 5.9 on 35 legs. Keep choosing floors by price band: 96c+ is where placed rebounds floors have held. The feed only annotates. |
| **Right-tail breakouts / NO ceilings** | Null. Neither flag moves NO ceilings on the box panel (differences of 0.3 points or less) or on real NO legs (−0.6 ± 3.0 for the opponent flag). The placement gate already confines rebounds NO legs to rung 16+. |
| **Tail-total and spread boosters** | Not applicable. Team-level versions were null in CLA-139 [R]; nothing here changes that. |
| **Dabble 16-leg accuracy** | No evidence. Only 49 graded Dabble rebound legs joined in CLA-139 [R]; I did not re-score them. The feed supplies `player_key` so that flags can be logged on every slip from now on. Slips stay at exactly 16 legs. |
| **Combo multiplier efficiency** | No effect. The feed changes no leg set and no price. |
| **Pre-bet and post-mortem auditing** | This is the feed's use. It gives the audit a dated, tested annotation and gives the post-mortem the log that the forward tests need. |

**Scale of what is at stake, in dollars (illustration, not a forecast).** Take a $5.00 ticket that pays $50.00 and wins 9.0% of the time, with one YES rebounds floor that truly hits 88% while priced as 92%. Replacing it with a different player's floor that truly hits 92% at the same price lifts the ticket's win chance to 9.4% and its expected payout from $4.50 to $4.70, a gain of $0.20 per $5.00 ticket. That is the size of the prize *if* the 4-point opponent effect is real. It is not established, so the stake change today is $0.00.

---

## 8. Exact tier: contract for the real tracking fields

Not on disk; nothing below has run against real data.

- **Source** [R, catalog]: NBA Stats `leaguedashptstats` with `PtMeasureType=Rebounding`; game level `boxscoreplayertrackv3`.
- **Required headers** [U]: `PLAYER_ID`, `OREB`, `OREB_CONTEST`, `OREB_UNCONTEST`, `DREB`, `DREB_CONTEST`, `DREB_UNCONTEST`. These names are from memory of the `nba_api` documentation. `validate_tracking_headers` raises if any is absent, and `exact_shares` raises if contested + uncontested does not equal the rebound count.
- **Pull rule:** `PerMode=Totals`, `DateFrom` = season start, `DateTo` = slate date minus one day, one saved snapshot per day. `attach_exact` refuses a snapshot whose `DateTo` is not strictly before the slate date. A single season-to-date snapshot joined to earlier games would leak each game's own result.
- **Output:** the same row with `tier = tracking_exact` and three filled fields: `reb_contest_pct_exact` = (contested offensive + contested defensive) ÷ rebounds, `dreb_contest_pct_exact`, `oreb_contest_pct_exact`. All inert fields unchanged.
- **First checks when data arrives** (from CLA-139 §8.6 [R]): odd-even reliability of the exact defensive contested share at 40 defensive rebounds per half must be 0.5 or more (the twin's is 0.28); then correlate with `cdsh_z10`; only then rerun section 6.

---

## 9. Promotion criteria

All written before any forward data. Until every gate for a use is met, `PROMOTED` stays `False` in code and the validator rejects any row that says otherwise.

**G0 — engineering gate (before any consumer reads the file).**
1. `--selftest` and all 60 unittest cases pass where Python runs.
2. Python output equals `stage_a_pg.jsonl` on all 344 games and `shadow_nba02_2026-12-27.jsonl` on all 424 rows (ignoring the build time).
3. `OK_STALE` share under 10% of eligible rows on three consecutive slates, which needs the missing summaries (ticket T2).
4. The file is written at least 60 minutes before first tip on ten consecutive slates.

**G1 — `OPP_CRASH` on YES rebounds floors (primary; CLA-139 test T1, unchanged).**
- Sample: 300 or more new flagged YES rebounds legs with quote width under 5c, on 15 or more new slates, from 8 or more flagged opponents. Legs dated on or before December 25, 2026 do not count. **Current count: 0.**
- Pass if all hold: flagged minus unflagged hit − ask is −4 points or lower with date-clustered z of −1.64 or lower; 70% or more of flagged opponents with 15+ legs are negative; the section 6.4 rule has Brier no worse than the ask on all YES legs and better on flagged legs; new box data show rebounds ÷ expected under 0.97 against flagged opponents.
- If it passes: propose to the owner one soft rule, "for a YES *PROT rebounds floor at rung 4+ against a flagged opponent, **switch to a different player**". Never a tighter rung, never an unprotected leg, and if the replacement is at its exposure cap, another player again.
- Between −2 and −4 after 300 legs: extend to 600. Above −2: close as a negative result.

**G2 — `GUARD_CTW_HI` (CLA-139 test T2, with one amendment).**
- Original: 400 or more new flagged guard legs on 15 or more slates; pass only at −4 points or lower with player-clustered z of −2 or lower and the top sextile at least as bad as the band below it.
- Amendment proposed here, before forward data: **stop early for futility** if the first 200 new flagged guard legs show a gap above −2 points. Reason: the only out-of-sample look so far is +8.0 ± 4.2.

**G3 — exact tier.** Section 8 checks, then a Brier improvement with date-clustered z of 2 or more in at least one 90%+ class on the box panel and no deterioration against the ask in expanding refits.

**G4 — player-share twin as a probability input.** Closed. Reopen only through G3.

Sunset: if G1 has not reached 300 flagged legs by the end of the 2026-27 regular season, close it with whatever sample exists and report the estimate with its interval.

---

## 10. Tickets

| # | Ticket | Owner | Size |
|---|---|---|---|
| T1 | Run `--selftest` and the unittest file where Python is allowed; fix any difference from the jq goldens in the Python, not in the goldens | any worker with Python | 15 min |
| T2 | Backfill ESPN NBA summaries for the December 22, 23, 24 and 26 slates into `data/raw/nba_v2/summary/`. Every as-of NBA feature in the repo is stale without them, not only this one | collector owner | small |
| T3 | Daily build after the forecast file is written (08:01 UTC today): stage A incrementally, then B and C | scheduler owner; proposal only, nothing was scheduled | small |
| T4 | Pre-bet audit: copy `flags`, `status`, `ctw_z10`, `opp_orb_asof` into the receipt for `KXNBAREB`, `KXNBAREBPROT` and `KXNBAPRA` legs; no status change | audit owner | small |
| T5 | Post-mortem: store the row's flags beside every settled rebounds leg (Kalshi and Dabble) | post-mortem owner | small |
| T6 | Decide whether to pull NBA Stats tracking daily (section 8). Web access is withheld in this runner, so the endpoint and its headers remain unverified | owner decision | — |

---

## 11. Traps met

- **A panel join hides dates.** Joining legs through a feature panel dropped 825 legs in CLA-139. Building features directly for each (date, player) target recovers them and turns them into a holdout.
- **Three clusters are not a standard error.** The holdout has three dates once thin players are removed; its date-clustered errors (some as small as ±0.4) are artefacts. I report player- and game-clustered errors there.
- **A void is not a miss.** Counting the one void *PROT leg as a miss moved the placed hit rate from 89.9% to 89.4%.
- **Hyphenated first names.** The Kalshi player segment keeps only the first initial of a hyphenated first name.
- **File order is not time order.** A "last team" taken from the last row in a file flagged 8 players as traded; the chronological value flags 2 (Gary Trent Jr., Zeke Nnaji).
- **Rounding differs by language.** jq rounds half away from zero, Python rounds half to even; the port carries its own rounding function.
- **Same-slate leakage.** A UTC-day rule lets an early game on the target's own slate count as "earlier" for a late tip. The slate-date rule closes that.

---

## 12. Files

All under `research/claude_architect/reports/CLA-229_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `README.md` | — | run order, field guide, golden values, scoring programs |
| `stage_a_context.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq` | — | the three stages (executed inline) |
| `reb_contest_share.py`, `test_reb_contest_share.py` | — | Python port and 60 tests, **not executed** |
| `stage_a_pg.jsonl` | 7,578 | rebound-context rows, 344 games |
| `stage_b_asof.jsonl` | 9,299 | as-of rows: history, slate targets, leg targets |
| `targets_2026-12-27.jsonl`, `targets_legs.jsonl` | 424; 1 + 1,297 | target rows |
| `shadow_nba02_2026-12-27.jsonl` | 424 | today's shadow file |
| `legs229.jsonl` | 3,744 | real Kalshi rebounds legs with prototype features and a holdout marker |
| `wf229.jsonl` | 15,552 | CLA-139 out-of-fold rung rows with prototype features |
| `tests/` | — | three fixtures, three jq golden outputs, `assertions.jq` |

Constraints observed: no Python, DuckDB, parquet or gzip reader; no database opened; no production file edited; no bet, RFQ, commit or push; no web request.
