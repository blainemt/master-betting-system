# CLA-348 scripts: possession length and transition frequency, leg-selection rules (catalog row NCAAB-05)

Built 2026-12-27 (PT). Research and shadow use only: every stage row carries `prob_adjustment: 0`, nothing here places a bet, changes a stake or edits production code. No SQLite file was opened. `data/cbb/summaries` was not read. Analysis outcomes stop at 2026-12-25 (NBA) and 2026-12-23 (NCAAB); the Dec 27 and Dec 28 rows are pre-game features only.

Every program ran as an inline one-line `jq` call. Python and `jq -f` are refused in this runner, so each `.jq` file holds the body to paste between single quotes (no apostrophes inside). The bodies were cut out of the session's command log (`executed_commands.txt`), not re-typed.

`R` below is `research/claude_architect/reports`; `S` is this folder. Use absolute paths when running.

## Files

| File | Rows | Content |
|---|---:|---|
| `shadow_cla348_legrules_2026-12-27_28.jsonl` | 48 | S1 output: 12 NBA games of Dec 27 and 36 NCAAB games of Dec 28 (`cla348.legrules.v1`) |
| `fixtures_input_v2.json` | 13 games, 22 tickets | Lint fixture, v2. Game rows are the 12 Dec 27 NBA rows plus one synthetic NCAAB row. Players, mids and asks are made up and are not quotes |
| `fixtures_expected_v2.jsonl` | 23 | S2 v2 output on that fixture: 22 ticket rows and 1 wave row (7 BLOCK, 6 WARN, 9 PASS; one game over the wave cap) |
| `fixtures_input.json`, `fixtures_expected.jsonl` | 18 tickets; 19 rows | The v1 pair, kept for reference (7 BLOCK, 5 WARN, 6 PASS) |
| `edge_input.json`, `edge_expected_v2.jsonl` | 23 tickets; 24 rows | Constructed edge cases and the S2 v2 output on them. Includes the known defects, so it is a record of behaviour, not of intent |
| `d27_receipts_input.json`, `d27_receipts_lint.jsonl` | 29 output rows | Dec 27 receipts replay through the adapter and S2 v2, written by the main thread; see the report for what it shows |
| `out_p01.json` … `out_p13.json` (`out_p02_nba.json`, `out_p02_ncaab.json`) | 1 each | Saved outputs of the analysis passes, from the packaging re-run |
| `executed_commands.txt` | 54 | Every shell command of the main session, one per line, recovered from the session log |
| `fork_findings.md` | | Re-run comparison, stage identity checks and the defect list |
| `cla348_legrules.py`, `test_cla348_legrules.py` | | Python port of S1 and S2 v2 and its unittest file. **Never executed** |

## Row formats

**`cla348.legrules.v1`** (S1, one row per game): `sport`, `slate`, `game_id`, `tip_utc`, `home`, `away`, `source_status` (the CLA-253 feed status, for example `OK_STALE`), `leak_ok`, `shadow_only` (true), `prob_adjustment` (0), `live_ok` (false for NCAAB), `feat{poss_exp, apl_g, tr_g, apl_g_pct, tr_g_pct, total, spread}`, `pace_class` (`FAST` when the as-of percentile of game possession length is under 0.3333, `SLOW` above 0.6667, else `MID`; `NA` without a percentile), `transition_class` (`LO` / `MID` / `HI` on the same cuts of the transition percentile), `ot_risk` (NCAAB: `HI` when the absolute spread is under 3, `LO` at 13 or more, else `MID`; other sports `BASE`; `NA` without a spread), `no_over_ref{n_games, hit_at_close_plus_15, _20, _25}` (share of games whose total stayed under close + k: NBA 0.780 / 0.881 / 0.930 on 328 games, NCAAB 0.823 / 0.886 / 0.932 on 1,730), `tags{yes_floor, no_over_tail, side, dabble}`, `consumer{parlay_builder, dabble_builder, prebet_audit, postmortem}`.

**S2 input**: `{games: [S1 rows], tickets: [{ticket_id, mode ("kalshi" or "dabble"), rung, stake (dollars), shadow?, legs: [{sport, game_id, leg_type, side, market, player, team, thr, close, mid, ask, protected, owner_requested?}]}], wave_floor_dollars?}`. Leg types read by the lint: `player_floor` (Kalshi YES player prop, Dabble More), `player_ceiling` (Kalshi NO player prop, Dabble Less), `total_no_over`, `total_yes_over`, `total_no_under`, `total_yes_under`. Any other type is counted toward the game cap and nothing else.

**`cla348.ticketlint.v2`** (one row per ticket): `ticket_id`, `mode`, `rung`, `stake`, `n_legs`, `n_games`, `max_legs_one_game`, `game_cap` (the larger of the base cap and 25% of the legs, rounded down; base 4 for Dabble or a rung of 500 and up, else 3), `team_cap` (the larger of 2 and 15% of the legs, rounded down), `top_game_leg_share`, `top_game_risk_share` (share of the summed −ln(mid) carried by the top game), `n_boosters` (NO Over total legs), `p_mid_product`, `prob_adjustment` (0), `verdict` (BLOCK over WARN over PASS; INFO never changes it), `findings[{code, severity, leg_idx, game_id, …}]`.

| Code | Severity | Fires when |
|---|---|---|
| `SPORT_NOT_CORE` | BLOCK | sport is not one of NBA, NFL, NHL, NCAAB, NCAAF, MLB |
| `NCAAB_LIVE_EXCLUDED` | BLOCK | NCAAB leg on a Kalshi ticket not marked `shadow: true` |
| `PROT_REQUIRED` | BLOCK | Kalshi `player_floor` without `protected: true` |
| `PLAYER_NO_CEILING` / `OWNER_REQUESTED_NO` | BLOCK / INFO | Kalshi `player_ceiling`; INFO only when the leg has `owner_requested: true` |
| `DABBLE_NOT_16` | BLOCK | Dabble slip without exactly 16 legs |
| `PT_TOTAL_RUNGS_SAME_GAME` | BLOCK | two total legs of the same type in one game |
| `PT_TOTAL_CORRIDOR_INFO` | INFO | total legs of different types in one game |
| `PT_BOOSTER_DISTANCE` | BLOCK / WARN | NBA or NCAAB NO Over rung less than 20 / less than 25 points above the close (the leg's `close`, else the feed total) |
| `PT_BOOSTER_WITH_POINTS_FLOOR` | WARN | NO Over leg in a game that also holds a points floor |
| `PT_BOOSTER_SHARES_GAME` | INFO | NO Over leg in a game that holds another player floor |
| `PT_GAME_CAP`, `PT_TEAM_CAP` | WARN | legs in one game above `game_cap`; player legs on one team in one game above `team_cap` |
| `PT_PLAYER_DUP` | WARN | one player name on two legs |
| `PT_OT_RISK_INFO`, `PT_PACE_FLAG_INFO`, `PT_NO_FEED_ROW` | INFO | NO Over leg in an `ot_risk: HI` game; leg in a FAST, SLOW, HI or LO game; leg whose game has no S1 row |

**`cla348.wavelint.v2`** (last row): `scope`, `wave_dollars` (stakes of the Kalshi tickets in the input), `n_tickets`, `game_cap_dollars` (the larger of 25% of the wave and `wave_floor_dollars`, default $10), `exposure[{game_id, dollars_touching, dollars_leg_share, tickets, share_leg}]` sorted by leg-share dollars (a ticket's stake is split across its games in proportion to its legs), `over_cap` (games whose leg-share dollars exceed the cap), `verdicts` (count by verdict over all tickets, Dabble included).

## Programs and run commands

| Program | Command | Output |
|---|---|---|
| `s1_legrules.jq` | `cat R/CLA-253_scripts/shadow_poss_nba_2026-12-27.jsonl R/CLA-253_scripts/shadow_poss_ncaab_2026-12-28.jsonl \| jq -c -s '<body>'` | `shadow_cla348_legrules_2026-12-27_28.jsonl` |
| `f1_build_fixture.jq` (v2) | `jq -c -s '<body>' S/shadow_cla348_legrules_2026-12-27_28.jsonl` | `fixtures_input_v2.json` |
| `s2_ticketlint.jq` (v2) | `jq -c '<body>' S/fixtures_input_v2.json` | `fixtures_expected_v2.jsonl`; on `S/edge_input.json` gives `edge_expected_v2.jsonl` |
| `f1_build_fixture_v1.jq`, `s2_ticketlint_v1.jq` | same commands, v1 file names | `fixtures_input.json`, `fixtures_expected.jsonl` |
| `r1_receipts_adapter.jq` | saved by the main thread; its command is line 54 of `executed_commands.txt` | `d27_receipts_input.json` |
| `p01_leg_vs_pace_shock.jq` | `jq -s -c '<body>' R/CLA-253_scripts/pm253.jsonl` | `out_p01.json` |
| `p02_game_level_nba_ncaab.jq` | `cat R/CLA-163_scripts/nba_gf163.jsonl R/CLA-253_scripts/stage_b_nba.jsonl \| jq -c -n '<body>'` | `out_p02_nba.json` |
| `p02b_game_level_ncaab_variant.jq` | `cat R/CLA-344_scripts/g344.jsonl R/CLA-253_scripts/stage_b_ncaab.jsonl \| jq -c -n '<body>'` | `out_p02_ncaab.json` |
| `p03_pairs_tracked.jq` | `jq -s -c '<body>' R/CLA-253_scripts/pm253.jsonl` | `out_p03.json` |
| `p04_leg_vs_total_residual.jq` | `cat R/CLA-253_scripts/stage_a_nba.jsonl R/CLA-253_scripts/pm253.jsonl \| jq -c -n '<body>'` | `out_p04.json` |
| `p05_ot_by_spread.jq` | `cat R/CLA-344_scripts/g344.jsonl R/CLA-163_scripts/nba_gf163.jsonl \| jq -c -n '<body>'` | `out_p05.json` |
| `p06_winning_side.jq` | `cat R/CLA-253_scripts/stage_b_nba.jsonl R/CLA-253_scripts/stage_b_ncaab.jsonl \| jq -c -n '<body>'` | `out_p06.json` |
| `p07_dabble_pairs.jq` | `jq -s -c '<body>' R/CLA-055_scripts/legs_graded.jsonl` | `out_p07.json` |
| `p08_placed_ticket_concentration.jq` | `jq -s -c '<body>' research/loss_autopsy/legs_all.jsonl` | `out_p08.json` |
| `p09_placed_pairs.jq` | same input | `out_p09.json` |
| `p10_wf_class_table.jq` | `jq -s -c '<body>' R/CLA-253_scripts/legs253.jsonl` | `out_p10.json` |
| `p11_game_dispersion.jq` | same input as p04 | `out_p11.json` |
| `p12_prot_by_class.jq` | `jq -s -c '<body>' R/CLA-253_scripts/legs253.jsonl` | `out_p12.json` |
| `p13_abs_shock_predictability.jq` | same input as p06 | `out_p13.json` |

In a normal shell the bodies can be run from disk: `jq -c -f S/s2_ticketlint.jq S/fixtures_input_v2.json | diff - S/fixtures_expected_v2.jsonl` should print nothing. That form has not been tried here.

## What ran and what did not

- **Ran, twice with identical results:** all 13 analysis passes (main thread, then the packaging re-run; no value differs), S1 on the two CLA-253 shadow files (byte-identical to the stored file), S2 v1 on the v1 fixture and S2 v2 on the v2 fixture (both byte-identical to the stored expected files).
- **Ran once:** S2 v2 on `edge_input.json`; S2 v2 on a here-string of missing-key cases; S1 on ten constructed rows; the v2 fixture builder and the receipts adapter and replay (main thread only).
- **Did not run:** any Python (`cla348_legrules.py` and its tests are an unverified port); any `.jq` file from disk; S1 on a slate with graded outcomes (it has only been run on pre-game rows, so there is no replay of the tagger against results in this folder).

## Known defects

Listed with inputs and fixes in `fork_findings.md`. The ones to fix before the lint reads real receipts: an unrecognised `mode` string skips every standing-order check and returns PASS (D1, high); a string rung raises the game cap to 4 (D2); team-total and spread legs are unchecked (D3); same-direction totals under different type names are treated as a corridor (D4); player legs without a team escape the team cap silently (D5); an empty ticket passes (D6); sport labels are case-sensitive (D7). None of them changes a verdict in `fixtures_expected_v2.jsonl`.

Two notes on the analysis passes: p10 returns no Protected rows because those legs have no bid (p12 covers them against the ask), and the NBA run of p02 counts 62 games with unknown overtime status as regulation.

## Notes for reuse

- jq `//` treats `false` as missing; flags are tested with `== true` or `!= true`.
- Keep the substrings `git` and `env` out of inline jq programs in this runner, and keep each call under about 9,000 characters. The v2 lint body is about 5,800.
- Several JSON documents in one here-string (`<<< '{} {"tickets":[]}'`) run the stage once per document, which makes a quick crash test.
