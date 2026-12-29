# CLA-242 — Implementation Prototype: PP1 time-on-ice share

**Author:** Claude Architect (Worker 3) · **Run:** 2026-12-27, 6:59–7:45 AM PT · **Catalog item:** NHL-04 in `research/discovery/niche_micro_stats_catalog.md` · **Sport in scope:** NHL only (power-play ice time does not exist in the other five core sports) · **Status of everything below:** shadow only; no probability, gate, stake or ticket is changed

## 1. Verdict

**The prototype works and is ready to log. Nothing in it should move a probability or a stake.** It turns the ESPN game summaries already saved for grading into a per-skater power-play (PP) role record for every slate, joins that record to Kalshi legs, audits tickets and Dabble slips for same-unit exposure, and tags misses after the fact. It was run end to end on real data for the Dec 26 and Dec 27 slates and replayed over the season.

The earlier validation brief (CLA-152) rejected PP share as a pricing input. This build re-tested that on a forward day and a second leg panel, and the answer is the same.

| Item | Result | Decision |
|---|---|---|
| Feature build (share, rank, class, role change) | Reproduces CLA-152: 10-game share predicts tonight's share at r 0.878; the first-unit class is right 88.8% of the time (1,981 skater-games) | **Log it** |
| New: calibrated probability of first-unit deployment tonight | Walk-forward Brier 0.0695 against 0.1006 for the plain "top five on the team" rule (6,313 skater-games, 27 dates; difference −0.0311 ± 0.0028) | **Log it** (describes role certainty; not a leg price) |
| New: does a patchy archive break the feature? | No. With 3+ team games missing before the slate, correlation is 0.891 and the class is right 93.9% (379 skater-games) | **Class label usable today**; role-change tags still need the last game on file |
| First-unit NO legs at ask ≥ 0.90 (real Kalshi legs) | Hit 91.1% against a 91.7% mid: −0.6 ± 1.8 points (202 legs, 15 dates) | **No veto** |
| Role-up tag as a NO-leg veto | Wrong direction on all three panels: tagged NO legs hit above the price (+4.8 ± 3.4, +2.0 ± 9.9, +4.9 ± 4.6). A shift learned on earlier dates makes the mid worse (Brier +0.0012 ± 0.0017) | **Reject as a veto; keep the tag for audit** |
| Same-unit exposure rule | Two first-unit teammates' NO 2+ point legs miss together 1.58 times as often as independence implies (7.2% vs 4.5%, 1,393 real leg pairs); 78 of 112 real tickets with NHL skater legs held such a pair | **Adopt as an audit print now**; cap accounting after the gates in section 9 |
| Post-mortem tags | 78% of NO-leg misses with a box score were ordinary; 11% followed a deployment jump, 11% a heavy power-play night (367 misses) | **Log it** |
| Tail-total boosters | Expected team PP seconds correlate 0.075 with realized PP seconds and 0.10 with game goals | **Reject** (unchanged from CLA-152) |

What I am confident in: the build is leak-free (every feature uses games that started earlier; 0 failures in 14,497 rows), the ESPN box grades legs the same way the ledgers do (2,004 of 2,005 agree), and no PP tag beats the market mid. What I am less sure of: the size of the same-unit effect on real legs (15 dates), and anything about the Python port, which could not be executed here (section 2.3).

## 2. Data and constraints

### 2.1 Sources read

| Source | Content | Coverage |
|---|---|---|
| `data/raw/grading/espn_nhl_*.json` | ESPN summaries with per-skater `powerPlayTimeOnIce`, ice time, goals, assists, shots on goal | 317 final games, 2026-10-28 to 2026-12-26 PT; 11,412 skater-games |
| `data/predictions/nhl_2026-12-26.json`, `nhl_2026-12-27.json` | Production forecast universe (players, teams, points probability table) | 491 and 323 skaters |
| `data/raw/nhl_v2/espn/2026-12-2[3-7].json` | ESPN slate files: event ids, start times | Dec 26 (11 games), Dec 27 (7 games); none Dec 23–25 |
| `research/claude_architect/reports/CLA-153_scripts/sched.jsonl` | NHL schedule through Dec 22 (600 games) | used to count games missing from the archive |
| `research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl` | Tracked real Kalshi NHL points legs: last pre-game ask, mid, `cal_p`, result | 1,879 legs, 14 dates, Dec 3–21 |
| `research/claude_architect/reports/CLA-240_scripts/ft_dec26.jsonl` | Tracked Kalshi NHL points legs for Dec 26 (last pre-game quote, ungraded) | 299 legs; graded here from the ESPN box |
| `research/claude_architect/reports/CLA-239_scripts/trk_pts_2026-12-27.jsonl` | Tracker rows for tonight (quotes up to 6:08 AM PT) | 108 legs |
| `research/loss_autopsy/legs_all.jsonl` | Placed Kalshi tickets, one row per ticket leg, with ask and result | 224 tickets, 8,440 ticket-legs; 710 unique NHL player legs, Dec 1–22 |
| `research/claude_architect/reports/CLA-088_scripts/legs_u.jsonl` | Graded Dabble slip legs | 83 slips, 451 NHL legs |

### 2.2 What limits the data

- The ESPN folder holds 317 of the 611 games scheduled through Dec 26 (52%). There are no files for Dec 12–15 and Dec 18–22. No NHL games were played Dec 23–25.
- One partial season. Real legs cover 15 slate dates (tracked) and 10 (placed).
- Tracked legs are points only. Goals and assists legs exist only in the placed panel, which is selected by the production gate.
- The Dec 26 forward day is one slate. Every feature used for it was at least nine days old.
- Not read, by rule: `master.db`, `pm.db`, `snapshots.db`, any other SQLite file, any `-wal`/`-shm` file. No parquet file was read. No production code was read or changed.

### 2.3 What was executed and what was not

`python3` and `jq -f` are refused in the research runner. So:

| File | Executed here? | How |
|---|---|---|
| `stage_a_espn_pp.jq` … `stage_f_postmortem.jq` | **Yes**, as single-line inline `jq` programs | The saved files are the executed programs with line breaks added. The files themselves were not run with `jq -f` |
| `tests/` fixtures and goldens, 43 assertions | **Yes**, inline `jq`: 43 of 43 pass; a negative control fails as intended | section 8 |
| `pp1_toi_share.py`, `test_pp1_toi_share.py` | **No** | Python port of the six stages with a `--selftest` that compares against the `jq` goldens. Written, not run. Treat the `jq` outputs as the reference until the self-test passes |

Every number in this report comes from the `jq` runs. The programs and their inputs are listed in `CLA-242_scripts/README.md`.

## 3. Feature definitions

Terms. **PP seconds**: a skater's power-play ice time in one game. **Team PP seconds**: the sum of the team's skater PP seconds divided by 5 (median 240 s per team-game here; 10th and 90th percentiles 120 s and 464 s). **Share**: skater PP seconds ÷ team PP seconds over a window of games. **As of**: every window uses only games whose start time is strictly earlier than the scheduled start of the game being described.

| Field | Definition |
|---|---|
| `pp_share_l10`, `pp_share_l3`, `pp_share_last`, `pp_share_season` | Sum of the skater's PP seconds ÷ sum of team PP seconds over his last 10 / 3 / 1 / all earlier dressed games with this team. Null if the team PP seconds in the window sum to under 1 |
| `pp_share_blend` | Mean of `pp_share_l3` and `pp_share_l10` (the 10-game value alone if the 3-game value is null) |
| `pp_rank5`, `in_unit5` | Rank within the team by summed PP seconds over the team's last 5 games on file (1 = most; ties broken by athlete id; 99 if absent). `in_unit5` = rank ≤ 5 |
| `pp1_unit_key` | Team plus the five top-ranked athlete ids, sorted |
| `pp_class` | `unknown` if fewer than 5 earlier dressed games; `PP1` if rank ≤ 5 and `pp_share_l10` ≥ 0.45; `PP2` if `pp_share_l10` ≥ 0.15; else `noPP` |
| `pp_share_delta_last`, `pp_role_change` | Last-game share minus 10-game share; `up` at ≥ +0.25, `down` at ≤ −0.25, else `none` |
| `p_first_unit_tonight` | Estimated probability that the skater plays ≥ 0.45 of his team's PP time tonight. Lookup by ten bins of `pp_share_blend` (edges 0.05, 0.15, … 0.85) × `in_unit5`, counted on all earlier dates, each cell shrunk toward its bin's pooled rate with 20 pseudo-observations. Null until 500 training rows exist |
| `exposure_group` | `nhl:pp1:<slate date>:<team>` for PP1-class skaters, else null |
| `pp_share_sd10`, `games_ge45_l10`, `dressed_l5`, `pp_toi_frac_l10` | Standard deviation of per-game share over the last 10 (games with ≥ 60 s of team PP time); count of those games at ≥ 0.45; games dressed in the team's last 5; PP seconds ÷ total ice time |
| `team_pp_sec_l10`, `opp_pp_sec_allowed_l10`, `exp_team_pp_sec`, `exp_player_pp_sec` | Team PP seconds per game (last 10); opponent's PP seconds conceded per game (last 10); their mean; that mean × blend. Context only: section 6.8 shows it does not forecast |
| `coverage.*` | Last game on file for player and team, feature age in days, scheduled team games missing since the last file, and how many of the team's last 10 scheduled games are on file |

Thresholds 0.45, 0.15, ±0.25 and 0.80 are CLA-152's, fixed before any leg was scored. The first-unit bins and the 20 pseudo-observations were set once, before scoring, and not tuned.

Flags on a player row: `PP1`, `STAR_SHARE` (10-game share ≥ 0.80), `ROLE_UP`, `ROLE_DOWN`, `ROLE_UNSTABLE` (share SD ≥ 0.20, the 90th percentile), `FIRST_UNIT_UNCERTAIN` (0.25 ≤ probability ≤ 0.75), `STALE_FEATURE` (player's last file over 4 days old), `TEAM_GAMES_MISSING`, `LOW_COVERAGE` (under 5 of the last 10 scheduled games on file), `TEAM_CHANGED`.

Status: `OK`; `OK_STALE` (age over 4 days or a team game missing); `THIN_SAMPLE` (1–4 earlier games); `NO_HISTORY`; `NO_NAME_MATCH`; `AMBIGUOUS_NAME`.

## 4. Prototype design

Six stages. Each reads JSON or JSONL and writes JSONL. Folder: `research/claude_architect/reports/CLA-242_scripts/`.

| Stage | Program | Input | Output (this run) |
|---|---|---|---|
| A | `stage_a_espn_pp.jq` | ESPN summaries | `stage_a_games.jsonl`: 317 games |
| B | `stage_b_asof.jq` | Stage A rows + schedule rows + target rows | `stage_b_asof.jsonl`: 11,412 history rows (each with its own strictly-earlier features and its outcome) + 3,085 target rows |
| C | `stage_c_shadow.jq` | Stage B rows | `shadow_all.jsonl` (14,497 player rows); `shadow_nhl04_2026-12-26.jsonl` (491); `shadow_nhl04_2026-12-27.jsonl` (323) |
| D | `stage_d_leg_join.jq` | Player rows + leg rows | `shadow_legs_all.jsonl` (2,996 legs); `shadow_legs_nhl04_2026-12-27.jsonl` (108) |
| E | `stage_e_slip_audit.jq` | Leg rows + player rows + slip-leg rows | `shadow_slips_replay.jsonl` (224 Kalshi tickets, 83 Dabble slips) |
| F | `stage_f_postmortem.jq` | Graded leg rows | `postmortem_nhl04_dec01_dec26.jsonl` (2,871 graded legs) |

Design points that matter for correctness:

1. **One code path for history and for tonight.** A target is any row with a date, team, opponent, start time and either a full name or the Kalshi player code. History rows and targets call the same feature function, which filters `game start < as-of`. The leak check (`last game used ≥ target start`) returned 0 of 14,497.
2. **Name matching.** Full name (accents folded, letters only) within the team; then the same name on another team (flag `TEAM_CHANGED`, features restart on the new team); then initial + surname within the team if exactly one player matches; otherwise `AMBIGUOUS_NAME` or `NO_NAME_MATCH`. For tonight: 308 by name, 1 by code, 1 changed team, 13 unmatched (players with no ESPN game on file). Before accent folding, five more were lost (ESPN writes "Stutzle", the forecast file "Stützle").
3. **Legs join on slate date + team + initial-and-surname key** taken from the ticker. All 1,879 tracked legs, all 710 placed legs, all 108 of tonight's legs and 294 of 299 Dec 26 legs joined.
4. **Grading from the box.** A leg with no ledger result is graded from ESPN points, goals or assists. Where both exist they agree on 1,507 of 1,508 tracked legs and 497 of 497 placed legs.
5. **Placed legs use features as of midnight PT on the slate date**, so a ticket placed after the puck dropped cannot see its own game.

Daily run order (paths typed in full in the README):

```
cat data/raw/grading/espn_nhl_*.json | jq -c '<stage A>'                      > stage_a_games.jsonl
<slate builder: forecast file + ESPN slate file + schedule>                   > slate_inputs.jsonl
cat stage_a_games.jsonl slate_inputs.jsonl | jq -s -c '<stage B>'              > stage_b_asof.jsonl
jq -s -c '<stage C>' stage_b_asof.jsonl                                        > shadow_nhl04_<date>.jsonl
cat shadow_nhl04_<date>.jsonl leg_in.jsonl | jq -s -c '<stage D>'              > shadow_legs_nhl04_<date>.jsonl
cat shadow_legs…jsonl shadow_nhl04…jsonl slip_in.jsonl | jq -s -c '<stage E>'  > shadow_slips_<date>.jsonl
jq -c '<stage F>' shadow_legs_<graded date>.jsonl                              > postmortem_nhl04_<date>.jsonl
```

Stages A and B took well under two minutes each on the full season; the rest ran in seconds.

## 5. Shadow-output schemas

Four schemas. Every row carries `promoted: false`, `action: "NONE"` and `max_stake_change_usd: 0`; player and leg rows also carry `leg_adjust_pp: 0`.

### 5.1 Player row — `cla242.nhl04.v1` (one per skater per scheduled game; 38 top-level fields)

| Group | Fields |
|---|---|
| Keys | `schema_version`, `row_type` (`player`), `source` (`slate_forecast`, `replay_game`, `replay_leg`, `replay_placed`), `sport`, `slate_date`, `event_id` (ESPN), `nhl_game_id`, `start_utc`, `team`, `opponent`, `home_away`, `player_name`, `player_key` (letters only), `kalshi_code_key` (initial + surname, capitals), `espn_athlete_id`, `nhl_player_id`, `position`, `match`, `status` |
| Role | `pp_class`, `pp_share_delta_last`, `pp_role_change`, `p_first_unit_tonight`, `p_first_unit_train_n`, `exposure_group`, `pp1_unit_key`, `in_unit5` |
| `features` (20) | `prior_games`, `team_prior_games`, `pp_share_l10`, `pp_share_l3`, `pp_share_last`, `pp_share_season`, `pp_share_blend`, `pp_rank5`, `pp_share_sd10`, `games_ge45_l10`, `dressed_l5`, `pp_toi_frac_l10`, `team_pp_sec_l10`, `opp_pp_sec_allowed_l10`, `exp_team_pp_sec`, `exp_player_pp_sec`, `pts_pg_l10`, `goals_pg_l10`, `sog_pg_l10`, `toi_sec_l10` |
| `coverage` | `player_last_game`, `team_last_game`, `feature_age_days`, `team_age_days`, `team_games_missing`, `sched10`, `cov10` |
| Advice | `flags` (list), `advisory.no_ceiling` (`NEUTRAL`, `CAUTION`), `advisory.yes_floor` (`NEUTRAL`, `PREFER`, `CAUTION`), `advisory.provenance` (`OK`, `LADDER_ONLY_RISK`) |
| `prod` | `points_mean`, `p_pts_ge1`, `p_pts_ge2`, `p_pts_ge3`, `generated_utc`, `features_asof` — copied from the production forecast for side-by-side reading; null in replays |
| Control | `applies_to`, `promoted`, `action`, `leg_adjust_pp`, `max_stake_change_usd` |
| `outcome` | `pp_sec`, `team_pp_sec`, `pp_share`, `points`, `goals`, `assists`, `sog`, `toi_sec` once the game's summary is on file; null before |

`advisory.no_ceiling = CAUTION` when `ROLE_UP` is set. `advisory.yes_floor = PREFER` when `STAR_SHARE` is set and the status is `OK`; `CAUTION` when `ROLE_DOWN` is set. `advisory.provenance = LADDER_ONLY_RISK` for PP1 and PP2 skaters: an own-rate ladder with no PP input ran 2–6 points high on these players in CLA-152. These are labels for people reading the audit. Section 6 shows none of them earns a price change.

### 5.2 Leg row — `cla242.nhl04.leg.v1` (one per Kalshi leg)

`ticker`, `leg` (`ticker:side`), `series`, `side`, `rung`, `stat`, `is_prot`, `team`, `kalshi_code_key`, `player_name`, `event_id`, `tip_local`, `quote_logged_at`, `quote_before_start`, `ask`, `bid`, `mid`, `width`, `cal_p`, `model_p`, `joined`, `join_status` (`OK`, `NO_SHADOW_ROW`, `AMBIGUOUS`), `status`, `pp_class`, `pp_role_change`, `pp_share_l10`, `pp_share_last`, `pp_share_delta_last`, `p_first_unit_tonight`, `exposure_group`, `pp1_unit_key`, `feature_age_days`, `team_games_missing`, `player_flags`, `leg_tags`, `advisory_codes`, `flag_applies` (always false), `promoted`, `action`, `gate_decision_changed` (always false), `leg_adjust_pp`, `max_stake_change_usd`, `result`, `result_source` (`ledger`, `espn_box`), `box_result`, `outcome_stat`, `outcome_pp_share`, `outcome_team_pp_sec`.

`leg_tags`: `NO_ON_PP1`, `NO_ROLE_UP`, `NO_ROLE_DOWN`, `YES_STAR_SHARE`, `YES_ROLE_DOWN`, `YES_NOT_PROT`, `FIRST_UNIT_UNCERTAIN`, `STALE_FEATURE`, `WIDE_QUOTE` (width ≥ 5 cents).
`advisory_codes`: `CHECK_PROB_SOURCE_HAS_PP_INPUT`, `COUNT_AS_ONE_EXPOSURE`, `YES_PLAYER_PROP_REQUIRES_PROT`, `SHADOW_CAUTION_ROLE_UP`.

### 5.3 Slip row — `cla242.nhl04.slip.v1` (one per Kalshi ticket or Dabble slip)

`slip_id`, `kind` (`kalshi_combo`, `dabble16`), `slate_date`, `n_legs`, `declared_size`, `n_nhl_legs`, `n_joined`, `n_pp1_legs`, `groups` (per exposure group: legs, players, players missed), `same_unit_pairs`, `max_unit_players`, `effective_exposures` (legs minus the extra legs inside each group), `yes_without_prot`, `role_up_no_legs`, `dabble_16_ok`, `advisories` (`SAME_PP1_UNIT_PAIR`, `YES_PLAYER_PROP_REQUIRES_PROT`, `SHADOW_CAUTION_ROLE_UP`, `DABBLE_SLIP_NOT_16`), `replacement_rule`, `action`, `promoted`, `max_stake_change_usd`, `n_missed`, `ask_product`, `ticket_won`, `ticket_pnl_usd`.

### 5.4 Post-mortem row — `cla242.nhl04.pm.v1` (one per graded leg)

Leg keys, `ask`, `mid`, `result`, `pp_class`, `pp_role_change`, `pp_share_l10`, `p_first_unit_tonight`, `realized_pp_share`, `deploy_delta` (realized share minus 10-game share), `realized_team_pp_sec`, `outcome_stat`, `exposure_group`, `pm_tags` (`DEPLOY_UP` ≥ +0.25, `DEPLOY_DOWN` ≤ −0.25, `TEAM_PP_HEAVY` ≥ 460 s, `TEAM_PP_LIGHT` ≤ 120 s, `NO_BOX`, and the pre-game tags prefixed `PRE_`), `miss_class` (null for a hit; `DEPLOYMENT_SURPRISE`, `PP_VOLUME`, `ORDINARY`, `NO_BOX` for a miss).

### 5.5 How each reader uses the rows

The three consumers were not opened in this run (`research/live_snipe/select_combo.py`, `preplacement_gate.py`, the `research/dabble16_daily` builder and `research/loss_autopsy` are named from directory listings only). The contract below is what the rows support.

| Reader | Reads | Does | Must not do |
|---|---|---|---|
| Kalshi parlay builder | Leg rows by `leg` | Prints `leg_tags` and `advisory_codes` beside each NHL skater leg. Keeps Protected Picks on. Treats `YES_PLAYER_PROP_REQUIRES_PROT` as a reminder of the standing rule: every YES player prop must be a `*PROT` contract. No NHL `*PROT` series appears in any panel read here, so NHL YES skater legs are not placeable today | Change a probability, drop a leg, or resize a stake because of a PP tag |
| Dabble 16-leg builder | Player rows by `event_id` + `player_key` | Counts PP1 skaters per `exposure_group`. Confirms the slip has exactly 16 legs. When a safer ceiling rung is at its exposure cap, takes a different player whose `exposure_group` is null or not already on the slip (`pick_replacement` in the Python port); never a tighter rung on the same player | Count two first-unit teammates as two independent exposures |
| Pre-bet audit | Slip rows | Prints `SAME_PP1_UNIT_PAIR` with the group and players; prints `CHECK_PROB_SOURCE_HAS_PP_INPUT` when the leg's probability came from an own-rate ladder; prints the feature age | Block a ticket |
| Post-mortem | Post-mortem rows | Counts misses by `miss_class`; lists `DEPLOY_UP` misses that carried a pre-game tag | Treat `deploy_delta` as something knowable before the game |

## 6. Backtest results

Terms. **Ask**: last pre-game price to buy the leg. **Mid**: midpoint of that quote. **Gap**: hit rate minus mean mid (or minus ask where no mid exists), in points. **± value**: one standard error clustered by slate date (by game for the single forward day). **Brier**: mean squared error of the probability; lower is better. All splits are chronological; every feature was built before the game.

### 6.1 Is the feature valid, and does a patchy archive break it?

Sample: 7,174 skater-games in 242 games with a known class and at least 120 s of team PP time.

| Predictor of tonight's realized share | Correlation | Mean absolute error |
|---|---:|---:|
| Last 10 games | 0.878 | 0.096 |
| Last 3 games | 0.879 | — |
| Last game | 0.837 | — |
| Blend of last 3 and last 10 | 0.886 | 0.093 |

The PP1 class plays ≥ 0.45 of the team's PP time 88.8% of the time (1,981 skater-games); 10.5% of other skaters do. These match CLA-152 to the third decimal.

| Archive state before the game | Skater-games | Blend correlation | PP1 class right |
|---|---:|---:|---:|
| Fresh (file ≤ 4 days old, no team game missing) | 5,868 | 0.889 | 88.8% of 1,649 |
| 1–2 team games missing | 562 | 0.868 | 87.1% of 163 |
| 3+ team games missing | 379 | 0.891 | 93.9% of 98 |
| Player's last file over 7 days old | 578 | 0.882 | 91.0% of 133 |
| Under 5 of last 10 scheduled games on file | 103 | 0.887 | 26 of 26 |

Power-play roles are persistent enough that the class label survives gaps of a week or more. CLA-152 wrote that the shadow log would mean nothing until every game was archived; for the class label that was too strict. It still holds for the role-change tag, which is defined on the last game.

Role changes mostly revert. After a jump of +0.25 or more (359 skater-games), mean share went from 0.415 (10-game) to 0.780 (last game) and then 0.511 tonight: about a quarter of the jump is kept. After a drop (277), 0.477 → 0.123 → 0.373.

### 6.2 First-unit probability, walk-forward

Each date is scored with a table counted only on earlier dates. Event: realized share ≥ 0.45 (base rate 32.0%). 6,313 skater-games, 27 dates, Nov 15–Dec 26.

| Forecast | Brier |
|---|---:|
| `p_first_unit_tonight` | **0.0695** |
| Blend share used directly as a probability | 0.0847 |
| "In the team's top five" as 0/1 | 0.1006 |
| "10-game share ≥ 0.45" as 0/1 | 0.1004 |
| PP1 class as 0/1 | 0.1049 |
| Constant base rate | 0.2175 |

Paired differences against the top-five rule: −0.0311 ± 0.0028; against the class: −0.0354 ± 0.0028; against the blend: −0.0152 ± 0.0010. Accuracy at a 0.5 cut: 91.0% (top-five rule 89.9%). The gain holds in each of four date blocks (0.0708, 0.0712, 0.0635, 0.0729 against 0.0983, 0.1031, 0.0963, 0.1052).

| Predicted band | n | Mean predicted | Observed |
|---|---:|---:|---:|
| 0–0.05 | 2,497 | 0.006 | 0.008 |
| 0.05–0.15 | 861 | 0.082 | 0.057 |
| 0.15–0.30 | 596 | 0.187 | 0.186 |
| 0.30–0.50 | 443 | 0.369 | 0.352 |
| 0.50–0.70 | 274 | 0.599 | 0.606 |
| 0.70–0.85 | 503 | 0.799 | 0.857 |
| 0.85–0.95 | 641 | 0.943 | 0.945 |
| 0.95–1.00 | 498 | 0.976 | 0.962 |

The 815 rows flagged `FIRST_UNIT_UNCERTAIN` averaged 0.486 predicted and 0.488 observed. So the field says what it claims about deployment. Section 6.3 shows it says nothing extra about leg prices.

### 6.3 Real Kalshi points legs: do the tags beat the mid?

Tracked legs with a pre-start quote under 5 cents wide and a known class: 2,098 (2,054 NO, 44 YES). "Dev" is Dec 3–21 (14 dates, the window CLA-152 used). "Forward" is Dec 26, which no earlier brief scored.

Baseline calibration of NO legs, both windows (15 dates):

| Ask band | Legs | Hit | Mean ask | Mean mid | Gap vs mid | Brier (mid) | Brier (ask) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.50–0.70 | 200 | 61.0% | 65.0% | 64.3% | −3.3 ± 4.1 | 0.2393 | 0.2402 |
| 0.70–0.80 | 438 | 72.8% | 74.7% | 73.9% | −1.1 ± 2.6 | 0.1968 | 0.1968 |
| 0.80–0.85 | 352 | 87.2% | 82.2% | 81.4% | +5.8 ± 1.9 | 0.1142 | 0.1133 |
| 0.85–0.90 | 465 | 86.5% | 87.1% | 86.3% | +0.2 ± 2.3 | 0.1177 | 0.1178 |
| 0.90–0.95 | 503 | 92.2% | 91.8% | 91.0% | +1.3 ± 1.2 | 0.0718 | 0.0717 |
| 0.95+ | 95 | 94.7% | 95.7% | 94.5% | +0.2 ± 2.4 | 0.0497 | 0.0500 |

Over all NO legs the Brier scores are 0.1327 (mid), 0.1326 (ask) and 0.1328 (production `cal_p`) in the dev window, and 0.1238, 0.1235, 0.1240 on the forward day. The three are the same forecast for practical purposes.

NO legs by tag:

| Tag | Dev legs | Dev hit / mid | Dev gap | Forward legs | Forward hit / mid | Forward gap |
|---|---:|---:|---:|---:|---:|---:|
| All | 1,786 | 82.9% / 82.1% | +0.8 ± 1.2 | 268 | 83.6% / 82.5% | +1.1 ± 2.5 |
| PP1 | 981 | 81.9% / 81.0% | +0.9 ± 1.4 | 124 | 85.5% / 83.0% | +2.5 ± 3.4 |
| PP2 | 592 | 84.6% / 84.4% | +0.2 ± 2.1 | 97 | 84.5% / 84.3% | +0.3 ± 3.7 |
| noPP | 213 | 83.1% / 81.2% | +1.9 ± 4.0 | 47 | 76.6% / 77.5% | −0.9 ± 4.5 |
| Role up | 150 | 86.7% / 81.9% | +4.8 ± 3.4 | 18 | 83.3% / 81.3% | +2.0 ± 9.9 |
| Role down | 118 | 88.1% / 84.1% | +4.1 ± 4.5 | 23 | 95.7% / 85.8% | +9.9 ± 3.5 |
| Star share | 144 | 79.9% / 78.2% | +1.6 ± 2.1 | 10 | 80.0% / 79.6% | +0.4 ± 15.2 |
| First unit uncertain | 312 | 86.9% / 84.8% | +2.1 ± 2.7 | 40 | 75.0% / 83.6% | −8.6 ± 4.7 |

At ask ≥ 0.90, both windows (598 NO legs, 15 dates):

| Tag | Legs | Hit | Mean ask | Mean mid | Gap vs mid |
|---|---:|---:|---:|---:|---:|
| All | 598 | 92.6% | 92.5% | 91.6% | +1.1 ± 1.2 |
| PP1 | 202 | 91.1% | 92.6% | 91.7% | −0.6 ± 1.8 |
| PP2 | 295 | 93.6% | 92.1% | 91.2% | +2.4 ± 1.7 |
| noPP | 101 | 93.1% | 93.1% | 92.2% | +0.9 ± 3.1 |
| Role up | 43 | 97.7% | 91.9% | 91.0% | +6.7 ± 2.3 |
| Role down | 38 | 97.4% | 92.1% | 91.3% | +6.1 ± 2.7 |

How to read this:

- **No class is mispriced.** PP1 NO legs sit within one standard error of the mid in both windows and at 90%+.
- **The role-up veto idea is contradicted.** CLA-152 kept "role up" as a possible NO-leg veto because production under-rated those players. Against the market the sign is the other way on every panel: NO legs on role-up players hit more often than priced. That fits section 6.1 (most of a jump reverts) but it is not an edge either: split at Dec 10, the role-up gap is +1.1 ± 5.0 before and +7.4 ± 3.4 after, and role-down shows the same late-only pattern (−0.1 ± 7.7, then +7.9 ± 3.3). All NO legs at 90%+ ran +4.8 on the forward day. The role tags rode a good stretch for NO legs in general.
- **Walk-forward confirms it.** Adding a shift for the tag, learned only on earlier dates (at least 20 tagged legs), to the mid in log-odds:

| Tag given a shift | Tagged test legs | Brier change vs mid (negative = better) |
|---|---:|---:|
| Role up | 148 | +0.00121 ± 0.00171 |
| Role down | 116 | +0.00867 ± 0.00761 |
| PP1 | 979 | +0.00032 ± 0.00020 |
| PP1, ask ≥ 0.90 | 173 | +0.00366 ± 0.00236 |
| First unit uncertain | 312 | +0.00126 ± 0.00159 |

  Every shift makes the mid worse.
- **Stacked rungs do not change the picture.** Keeping one rung per player-game (1,820 legs): all +1.1 ± 1.2, PP1 +1.4 ± 1.3, role up +3.3 ± 3.0, role down +5.8 ± 3.8, PP1 at 90%+ −0.7 ± 1.8.
- **The uncertain-role flag flips sign** between windows (+2.1, then −8.6). Noise.

YES legs: 44 in total, hit 81.8% against a 74.1% mid (+7.7 ± 3.8); the 21 on star-share players hit 90.5% against 76.3% (+14.2 ± 6.1). This repeats CLA-152's star-floor observation on a few more legs. It stays report-only for two reasons: 21 legs is not a sample, and none of these contracts is a `*PROT` contract, so the standing rule excludes them.

### 6.4 Placed legs (second panel, ask only)

654 graded unique legs from placed tickets with a known class, Dec 1–22 (630 NO). No mid is stored, so the gap is against the ask.

| Cell (NO legs) | Legs | Hit | Mean ask | Gap vs ask | Brier (ask) |
|---|---:|---:|---:|---:|---:|
| All | 630 | 85.7% | 86.0% | −0.3 ± 1.3 | 0.1159 |
| PP1 | 329 | 84.8% | 84.2% | +0.6 ± 2.0 | 0.1227 |
| PP2 | 200 | 85.5% | 87.3% | −1.8 ± 1.9 | 0.1187 |
| noPP | 101 | 89.1% | 89.0% | +0.1 ± 3.3 | 0.0885 |
| Role up | 56 | 89.3% | 84.4% | +4.9 ± 4.6 | 0.0976 |
| Role down | 32 | 84.4% | 86.2% | −1.8 ± 5.2 | 0.1237 |
| All, ask ≥ 0.90 | 230 | 92.6% | 92.5% | +0.1 ± 1.8 | 0.0690 |
| PP1, ask ≥ 0.90 | 86 | 93.0% | 92.6% | +0.5 ± 2.3 | 0.0654 |
| Points NO | 379 | 83.4% | 83.6% | −0.2 ± 1.9 | 0.1301 |
| Goals NO | 182 | 91.2% | 89.0% | +2.2 ± 1.3 | 0.0798 |
| Assists NO | 69 | 84.1% | 91.3% | −7.3 ± 5.3 | 0.1332 |

Same reading: calibrated at the ask, no PP class effect, role-down does not repeat. One item to watch and nothing more: assists NO legs under-hit (58 of 69), and 57 of the 69 are on first-unit players (47 of 57 hit against a 90.7% ask, −8.3 ± 6.0). That is 6 dates and a z of 1.4.

### 6.5 Same-unit pairs: the one stable PP fact

Season replay, pairs of PP1-class teammates in the same game (3,868 pairs, 244 games):

| Event for both players | Each player | Both, observed | Both, if independent | Ratio |
|---|---:|---:|---:|---:|
| 1+ point | 55.1% | 34.4% | 30.4% | 1.13 |
| 2+ points | 19.3% | 6.57% | 3.73% | 1.76 |
| 3+ points | 5.7% | 1.19% | 0.32% | 3.68 |

The 2+ point correlation (phi) is 0.182 in the first half of the season and 0.181 in the second. First-unit players on opposite teams in the same game show no such link (both at 2+: 3.09% against 3.78%, ratio 0.82).

Real Kalshi NO 2+ point legs, pairs on the same date (mid-based; 15 dates):

| Pair type | Pairs | Both hit | Product of mids | Both miss | Product of miss probabilities | Miss ratio |
|---|---:|---:|---:|---:|---:|---:|
| Same PP1 unit | 1,393 | 69.5% | 62.4% | 7.18% | 4.54% | 1.58 |
| Same team, not both PP1 | 4,061 | 75.0% | 71.7% | 3.18% | 2.22% | 1.43 |
| PP1, opposite teams, same game | 1,716 | 66.5% | 62.3% | 3.73% | 4.34% | 0.86 |
| PP1, different games | 29,188 | 67.5% | 62.7% | 3.00% | 4.34% | 0.69 |

What this means for a ticket:

- **Misses cluster.** Two NO legs on first-unit teammates lose together about 1.6 times as often as two independent legs at the same prices. For exposure caps they are one bet on "this power play has a quiet night", not two.
- **It does not lower an all-must-hit ticket's chance.** Positive dependence raises the chance that both hit: 69.5% against 62.4% for the product of mids. Part of that is the general +1 to +2 point NO-leg gap in this window (different-game pairs also beat their product by 4.8 points), so the same-unit increment is about +2.3 points; the season replay gives +2.8 (67.95% against 65.11%). The rule is therefore about risk concentration, not about removing the pair from a parlay.
- **Do not add a correlation haircut or bonus to the price.** Earlier briefs found a same-game overlay did not beat the product of asks on real fills (CLA-104) and that the GB-145 same-game haircut failed there (CLA-175); neither was re-tested here.

### 6.6 Slip audit on real tickets and Dabble slips

Kalshi (224 placed tickets, Dec 1–25, mean 37.7 legs; 4 won):

| Tickets | n | Mean legs | Mean product of asks | Mean legs missed | Won | P&L |
|---|---:|---:|---:|---:|---:|---:|
| With joined NHL skater legs | 112 | 38.6 | 0.030 | 6.0 | 0 | −$152.00 |
| … no same-unit pair | 34 | 29.5 | 0.018 | 5.4 | 0 | −$47.09 |
| … at least one same-unit pair | 78 | 42.6 | 0.035 | 6.3 | 0 | −$104.90 |

- 70% of tickets with NHL skater legs (78 of 112) held two or more first-unit teammates. The largest held 42 such pairs.
- Among 208 ticket-level units with two or more players, 152 had no player miss, 48 had one, 8 had two or more (3.8%). Units with one player missed 70 of 344 times (20.3%). At that single-player rate two independent players would both miss about 4.1% of the time, so the ticket file is too thin to show clustering on its own; the leg-pair table above is the evidence.
- 7 tickets carried a YES NHL player leg that was not a `*PROT` contract.

None of these tickets came within reach of winning (mean 6 legs missed), so the pairs did not decide any outcome here. The audit print is about knowing the exposure.

Dabble (83 slips on file; 48 have all 16 legs on file; 7 archive slips declare a size other than 16 and are flagged `DABBLE_SLIP_NOT_16`): 45 slips have NHL legs that join; 9 hold a same-unit pair. In 16 units with two or more players, two or more players missed 4 times (25%); single-player units missed 35 of 111 times (31.5%), which implies about 10% for two independent players. Direction as expected; 16 units is not a test.

### 6.7 Post-mortem attribution

NO legs with a box score and a known class. The tracked and placed panels overlap in legs, so read each row on its own.

| Panel | NO legs | Misses | Deployment surprise | PP volume | Ordinary |
|---|---:|---:|---:|---:|---:|
| Tracked, Dec 3–21 | 1,435 | 248 | 29 (11.7%) | 27 (10.9%) | 192 (77.4%) |
| Tracked, Dec 26 | 274 | 44 | 2 (4.5%) | 4 (9.1%) | 38 (86.4%) |
| Placed, Dec 1–22 | 452 | 75 | 8 (10.7%) | 10 (13.3%) | 57 (76.0%) |

- A realized deployment jump does cost NO legs: in the tracked panel, legs whose player's share rose 0.25 or more above his 10-game share hit 76.2% against an 82.4% ask (122 legs). That is hindsight. Only 21 of those 122 carried the pre-game `ROLE_UP` tag and 29 the uncertain-role flag.
- Heavy power-play nights (team PP time ≥ 460 s) cost too: 78.4% against 83.8% (125 legs), and 66.7% against 85.6% in the placed panel (30 legs). Section 6.8 shows they cannot be forecast.
- So a perfect pre-game lines source could address at most about one miss in nine, and penalty volume another one in nine. Roughly four in five NO misses had nothing to do with power-play deployment.

### 6.8 Use cases in the brief

| Use case | What the prototype gives | Evidence | Decision |
|---|---|---|---|
| Protected star floors | `STAR_SHARE`, `advisory.yes_floor`, `YES_NOT_PROT` | 21 real YES legs on star-share players hit 90.5% vs a 76.3% mid; none is `*PROT`; no NHL protected series seen | Report-only until an NHL `*PROT` series exists and the section 9 gates pass |
| Right-tail breakouts | `ROLE_UP`, `p_first_unit_tonight` | A breakout YES is the other side of a role-up NO leg, and those NO legs hit 86.7% against an 81.9% mid (150 legs): the market, if anything, over-prices the breakout | Reject |
| Independent tail-total and spread boosters | `exp_team_pp_sec` | Correlation with realized team PP seconds 0.075 (474 team-games); game-level correlation with goals 0.10 (230 games); goals by tercile of expected PP time 5.59, 6.66, 6.45 | Reject; field kept as context |
| Dabble 16-leg accuracy | `exposure_group`, `dabble_16_ok`, replacement rule | Misses cluster inside a unit (section 6.5); CLA-152 found no leg-level Dabble edge by class | Use for diversification and the 16-leg check only |
| Combo multiplier efficiency | Slip rows | Same-unit NO pairs do not lower a ticket's joint hit chance and do concentrate risk | Audit print; no price change |
| Pre-bet and post-mortem audit | Leg, slip and post-mortem rows | Sections 6.6 and 6.7 | Log |

## 7. Tonight's shadow output (Dec 27, built before any game started)

`shadow_nhl04_2026-12-27.jsonl`: 323 skaters, 7 games, 14 teams.

| Status | Rows | | Class | Rows | | Flag | Rows |
|---|---:|---|---|---:|---|---|---:|
| OK | 86 | | PP1 | 67 | | STALE_FEATURE | 219 |
| OK_STALE | 201 | | PP2 | 81 | | TEAM_GAMES_MISSING | 198 |
| THIN_SAMPLE | 22 | | noPP | 139 | | LOW_COVERAGE | 65 |
| NO_NAME_MATCH | 13 | | unknown | 36 | | ROLE_UNSTABLE | 38 |
| NO_HISTORY | 1 | | | | | FIRST_UNIT_UNCERTAIN | 35 |
| | | | | | | STAR_SHARE / ROLE_DOWN / ROLE_UP | 12 / 12 / 10 |

- Five teams are fresh (they played Dec 26 and the file is saved): BOS, CBJ, MTL, NJ, NYI. Nine teams were last on file between Dec 10 and Dec 17 with 2–4 games missing since: CHI, OTT, COL, ANA, NYR, PHI, EDM, DAL, STL. Their class labels are still trustworthy (section 6.1); their role-change tags describe games two weeks old and should be ignored.
- 14 exposure groups (eleven with five skaters, three with four).
- `shadow_legs_nhl04_2026-12-27.jsonl`: 108 tracked points legs (105 NO, 3 YES), all quoted before the start; only 41 had a quote under 5 cents wide at 6:08 AM. Of 35 NO legs at ask ≥ 0.90, 12 are on PP1 skaters, 17 PP2, 5 noPP. Two units have two players among those 35 (ANA: Sennecke and Gauthier; NJ: L. Hughes and Hischier), so each pair is one exposure. The three YES legs are not `*PROT` contracts and are tagged accordingly.
- Nothing in these files was applied to any ticket.

## 8. Unit tests

Fixtures are synthetic: 12 games between teams AAA and BBB (one against CCC), built so that one skater is promoted to the first unit over the last four games, one is demoted, one game has no power-play time at all, one player has an accented name in the forecast file, one changed teams, and five share an initial-and-surname key.

| Check group | Assertions | Examples |
|---|---:|---|
| Stage A | 3 | `3:20` parses to 200 s; goalies and empty stat rows dropped; Pacific date |
| Stage B | 11 | share = 200 ÷ 208 on the last game; a zero-PP game gives a null last-game share; a six-way tie in PP seconds ranks by id; all five match types; `Stützle` matches `Stutzle`; 2 scheduled games missing; a traded player restarts; no row uses a game at or after its own start |
| Stage C | 11 | classes and role labels at the cuts; `PREFER` only when status is `OK`; first-unit value 0.9601; probability null below the training gate; exposure group set if and only if PP1; shadow-only fields |
| Stage D | 8 | unjoined leg gets no tags; NO 2+ graded from 0 points; ledger result wins over the box; wide-quote tag at exactly 5 cents; YES without `*PROT` gets both markers and a `*PROT` ticker does not; assists leg graded on assists |
| Stage E | 6 | duplicate ticket row removed; 2 players = 1 pair, 3 players = 3 pairs; effective exposures; `dabble_16_ok` true at 16 and false at 15; a lost ticket stays `false`, not null |
| Stage F | 4 | hits carry no miss class; NO miss with a +0.57 deployment jump and YES miss with a drop are `DEPLOYMENT_SURPRISE`; ungraded legs excluded |

Result: **43 of 43 pass** (`tests/assertions_result.json`). Negative control: with `promoted` set to true on player rows, one pair added to every slip and every miss class overwritten, the five matching assertions fail and three untouched ones pass (`tests/assertions_negative_control.json`).

`test_pp1_toi_share.py` repeats these as `unittest` cases against the same goldens and adds self-contained examples. It has not been run. The stage C fixture run uses a training gate of 20 rows instead of 500; the Python function takes `min_train` as a parameter.

Two bugs the tests and the real-data checks caught while building: a `false // null` expression that turned every lost ticket's `ticket_won` into null, and accent-stripping that silently dropped five of tonight's players.

## 9. Promotion criteria

Nothing is promoted by this report. The table says what each piece would need.

| Piece | Now | Gate to change anything |
|---|---|---|
| Player, leg, slip and post-mortem logs | Ready | None for logging. First: run `python3 pp1_toi_share.py --selftest tests` and `python3 -m unittest test_pp1_toi_share -v`; both must pass before the Python port replaces the `jq` runs |
| D0 data gate | 52% of games archived | An ESPN summary saved for every final NHL game before the next slate; `cov10` ≥ 9 for a team before its role-change tags are read |
| Same-unit exposure rule in cap accounting (one exposure group = one exposure) | Miss ratio 1.58 on 1,393 real pairs, 15 dates; replay phi 0.18 in both halves | E1: at least 3,000 same-unit real leg pairs on at least 30 dates. E2: miss ratio ≥ 1.3 with the different-game ratio below it on the same dates. E3: replay phi ≥ 0.10 in each season half. E4: change limited to which legs share a cap; no probability, no price, stake change $0.00 per leg |
| `ROLE_UP` as a NO veto | Wrong sign on three panels | Closed. Kill rule from CLA-152 applies: after 1,000 tagged legs, drop the tag if the absolute gap is under 1.5 points |
| `ROLE_DOWN` NO preference | +4.1, +9.9, −1.8 across panels; late dates only | CLA-152 gates: ≥ 1,000 tagged graded legs on ≥ 40 dates; gap vs mid ≥ +3.0 with date-clustered z > 2.5; mid-plus-shift beats the mid walk-forward at z ≤ −2.0, overall and at ask ≥ 0.90; same sign in both halves and on 60% of dates with 10+ tagged legs; survives a continuous share control; built only from files stamped before the quote |
| `STAR_SHARE` YES floor | 21 legs at +14.2 ± 6.1 | An NHL `*PROT` series must exist; then the same gates with the YES sign |
| `p_first_unit_tonight` as a model input | Calibrated for deployment; null for legs | Must lower leg Brier against the mid walk-forward at z ≤ −2.0 on ≥ 2,000 legs |
| Assists NO on PP1 skaters | 47 of 57 against a 90.7% ask | Watch only; re-test at 300 legs |

Sample arithmetic: role-tagged NO legs arrive at about 11 per slate date (168 role-up and 141 role-down in 15 dates), so 1,000 tagged legs is roughly 90 slate dates. Same-unit pairs arrive at about 90 per date, so E1 is about 20 more dates.

## 10. Limits

- **One window.** 15 dates of tracked legs, 10 of placed legs, one forward slate, one partial season.
- **Many looks.** About 60 table cells and 5 walk-forward shifts were examined. Gaps near two standard errors (role-down on the forward day, role tags at 90%+) are what that many looks produce by chance.
- **Stale forward-day features.** All Dec 26 legs were scored with features at least nine days old. That is the pipeline's real state, but it means the role-change tags on that day were not fresh.
- **Team PP seconds are approximate.** Dividing skater PP seconds by 5 ignores four- and six-skater power plays.
- **The first-unit table is coarse** (20 cells) and was trained on 500 to 7,174 rows as the season went on; the 0.70–0.85 band ran 6 points low.
- **Pair tables use the mid as the marginal.** The product-of-mids baseline inherits the +1 to +2 point NO-leg gap in this window; compare same-unit pairs with different-game pairs, not with zero.
- **Placed legs are selected** by the production gate; tracked and placed panels share legs.
- **Trades.** History is kept per team, so a traded skater restarts as `NO_HISTORY`.
- **Ticket file.** Kalshi tickets averaged 38 legs and none with NHL legs won, so ticket-level outcomes carry no information about pairs.
- **Not verified:** the Python port and its tests (not executable here); the saved `.jq` files as files (their bodies ran inline); how the three consumers would read these rows (their code was not opened); the claims attributed to CLA-104 and CLA-175.

What would change the verdict: a full ESPN archive plus a second season in which a tag passes the section 9 gates against the mid, or timestamped pre-game power-play unit announcements that beat the mid on promoted players. Neither exists on disk today.

## 11. Files

Folder `research/claude_architect/reports/CLA-242_scripts/`:

- `README.md` — run order, input builders, every scoring program's selection, golden values, traps.
- `stage_a_espn_pp.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq`, `stage_d_leg_join.jq`, `stage_e_slip_audit.jq`, `stage_f_postmortem.jq` — the six stages.
- `pp1_toi_share.py`, `test_pp1_toi_share.py` — Python port and tests (not executed).
- `shadow_nhl04_2026-12-27.jsonl`, `shadow_legs_nhl04_2026-12-27.jsonl` — tonight's player and leg rows. `shadow_nhl04_2026-12-26.jsonl` — the forward day.
- `shadow_all.jsonl`, `shadow_legs_all.jsonl`, `shadow_slips_replay.jsonl`, `postmortem_nhl04_dec01_dec26.jsonl` — season replay outputs.
- `stage_a_games.jsonl`, `stage_b_asof.jsonl`, `slate_inputs.jsonl`, `replay_leg_targets.jsonl`, `replay_placed_targets.jsonl`, `leg_in.jsonl`, `leg_in_placed.jsonl`, `slip_in_kalshi.jsonl`, `slip_in_dabble.jsonl` — stage inputs.
- `res_P1_validity.json` … `res_P9_team_pp_totals.json` — the result objects behind every table.
- `tests/` — fixtures, goldens, `assertions_result.json`, `assertions_negative_control.json`.
