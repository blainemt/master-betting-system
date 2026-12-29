# CLA-348 packaging pass: re-run comparison and stage defects

Written 2026-12-27 (PT) by the packaging fork. Everything below was run as inline one-line `jq`; Python and `jq -f` are refused in this runner.

## 1. Program recovery

The executed commands were recovered from the session log into `executed_commands.txt` (one command per line). Every `.jq` file in this folder is the text between the single quotes of the command that ran, cut out with `split` on the quote character, not re-typed.

| File | Line of `executed_commands.txt` |
|---|---|
| `p01` … `p13` | 21, 23 (NBA) and 24 (NCAAB variant), 25, 26, 28, 29, 35, 36, 39, 38, 40, 43, 44 |
| `s1_legrules.jq` | 46 |
| `f1_build_fixture_v1.jq`, `s2_ticketlint_v1.jq` | 47, 48 |
| `f1_build_fixture.jq`, `s2_ticketlint.jq` (v2) | 52, 53 |

The two game-level programs are not one body: the NCAAB run (`p02b_game_level_ncaab_variant.jq`) drops games with unknown overtime status and has no `ot_known` field; the NBA run (`p02_game_level_nba_ncaab.jq`) keeps them.

## 2. Re-run of the analysis passes

All 13 passes (14 runs, p02 twice) were re-run from the same inputs and saved as `out_pNN.json`. **No value differs** from the output the main thread saw: every printed figure was compared for p05, p06, p07, p09, p10, p12 and p13 (full output) and the leading 400 to 1,500 characters for p01, p02 (both), p03, p04, p08 and p11.

Things a reader of the numbers should know (not mismatches):

- **p10 has no Protected rows.** Its first filter requires a bid, and all 351 Protected legs in `legs253.jsonl` have a null bid, so the `prot` population is empty and prints nothing. Protected legs are covered by p12 (against the ask).
- **p02 on the NBA counts 62 games with unknown overtime status as regulation** (328 games, 266 with a known flag). The overtime share of 11 games is out of 266, not 328.
- p08's `se_pp` uses uncentred per-game sums, so it is slightly wide.

## 3. Stage identity

| Stage | Input | Stored output | Result |
|---|---|---|---|
| S1 | CLA-253 shadow files for Dec 27 (NBA) and Dec 28 (NCAAB) | `shadow_cla348_legrules_2026-12-27_28.jsonl` | byte-identical |
| S2 v1 | `fixtures_input.json` | `fixtures_expected.jsonl` | byte-identical |
| S2 v2 | `fixtures_input_v2.json` | `fixtures_expected_v2.jsonl` | byte-identical |

The v2 fixture builder (`f1_build_fixture.jq`) was saved but not re-run by this pass.

## 4. Defects found by the edge-case desk check (S2 v2 unless noted)

Edge inputs: `edge_input.json` (23 tickets); output `edge_expected_v2.jsonl`. **No defect changes any verdict in `fixtures_expected_v2.jsonl`**: the fixture uses exact mode strings, numeric rungs, upper-case sports and named teams throughout. Several would matter on real receipts, where those conditions do not hold.

| Id | Severity | Defect | Minimal input | Proposed fix |
|---|---|---|---|---|
| D1 | **High** | A ticket whose `mode` is not exactly `kalshi` or `dabble` (for example `Kalshi`, or no mode) skips every standing-order check and returns PASS; it is also left out of the wave row | `N_mode_capitalised` (unprotected floor plus a player NO ceiling: PASS), `N2_mode_missing` (unprotected floor plus an NCAAB leg: PASS) | `(($t.mode // "") \| ascii_downcase) as $mode`, and emit `MODE_UNKNOWN` (BLOCK) when it is neither value |
| D2 | Medium | A rung passed as a string compares above 500 (jq orders strings above numbers), so the game cap becomes 4 | `T_rung_string`: rung `"100"`, four legs in one game, no `PT_GAME_CAP` | `(($t.rung \| tonumber?) // 0) >= 500` |
| D3 | Medium | Team-total and spread legs are outside the total set: two team-total rungs of one game plus the game total raise no rung, corridor or distance finding | `E_team_total_and_spread` (only `PT_GAME_CAP` fires) | add `team_total_*` types to `$tot` keyed by game, team and type, or emit `PT_UNCHECKED_LEG_TYPE` (INFO) |
| D4 | Medium | Same-direction total legs under different type names are treated as a corridor (INFO), not as two rungs (BLOCK): `total_no_over` with `total_yes_under` of one game both need a low total. Run inline: NO Over 245.5 with YES Under 240.5 in one game returned PASS with `PT_TOTAL_CORRIDOR_INFO` only | a ticket with those two legs in one game | group on direction: `no_over` and `yes_under` as "low", `yes_over` and `no_under` as "high" |
| D5 | Medium | Player legs without `team` are skipped by the team cap with no notice | `Y_team_missing_three_same_team`: three floors, one game, no team, PASS | emit `PT_TEAM_UNKNOWN` (INFO) per ticket, or have the adapter fill `team` |
| D6 | Medium | A ticket with zero legs returns PASS | `A_zero_legs` | `EMPTY_TICKET` (BLOCK) when `$n == 0` |
| D7 | Low | Sport labels are case-sensitive: `nba` is blocked as non-core. The placed-ticket table uses `nba`, `nhl`, `nfl`, `cbb` | `O_sport_lowercase` (BLOCK `SPORT_NOT_CORE`) | upper-case in the adapter and map `CBB` to `NCAAB`, `CFB` to `NCAAF` |
| D8 | Low | A NO Over leg with no threshold, or with no close on the leg and no feed total, gets no distance check and no finding | `X_booster_thr_null` (PASS, no finding) | `PT_BOOSTER_DISTANCE_UNKNOWN` (WARN) |
| D9 | Low | `side` is never read; a NO-side leg typed `player_floor` passes | `M_no_side_labelled_floor` | adapter sets `leg_type` from the side; lint asserts they agree |
| D10 | Low | A NO Over rung below the close is reported as `PT_BOOSTER_DISTANCE` with a negative distance. Verdict is right (BLOCK), wording is not | `C_thr_below_close` (distance −7) | separate code `PT_BOOSTER_BELOW_CLOSE` |
| D11 | Low | Duplicate `ticket_id` is not flagged; both rows count in the wave | `H_dup_id` | `DUP_TICKET_ID` (INFO) in the wave row |
| D12 | Low | NCAAB legs on a Dabble slip are not flagged (only Kalshi mode is checked). Whether the NCAAB exclusion covers Dabble is a policy question for the main thread | `G_dabble_mixed_sports`: three NCAAB legs pass, only the soccer leg blocks | if it does cover Dabble, drop the mode condition |
| D13 | Low | Wave row counts the dollars of BLOCK tickets and treats a null stake as $0; a $0 shadow ticket still counts in `n_tickets` | `S_stake_null` | report `dollars_blocked` separately; skip $0 tickets in the count |
| D14 | Low | `PT_PLAYER_DUP` keys on the player name alone, so namesakes on different teams collide and legs with no player name are skipped | by reading | key on player id, else name plus team |
| D15 | Low | `top_game_risk_share` ignores legs with a missing or non-positive mid and goes negative for a mid above 1 | by reading | clamp mid to (0, 1) |

Checked and found sound: distance edges (exactly 20 warns, exactly 25 passes; 219.7 − 199.7, 225.1 − 200.1 and 20.3 − 0.3 all landed on the right side with no float drift), a null rung (cap 3), a missing `games` key, a missing `tickets` key, a ticket with no `legs` key, a leg with no `game_id` (grouped as `NA`, `PT_NO_FEED_ROW`), a missing mid (product null), an NHL total leg (no basketball distance rule), opposite-side totals in one game (corridor, INFO). The missing-key cases (`{}`, an empty `tickets` array, a ticket with no `legs` key, a null `game_id`, a numeric `game_id` matched to a numeric feed id, `wave_floor_dollars: 0`) were run inline as a here-string and are not in `edge_input.json`. By reading, the v1 stage would stop with a jq error on three of them (`tickets` absent, `legs` absent, null `game_id` used as an object key); v1 was not run on them. v2 guards all three with `// []` and the `gk` key. None of the `//` uses can meet a legitimate `false` value except `owner_requested`, `protected` and `shadow`, which are compared with `== true` or `!= true`.

## 5. Defects in S1 (game tagger)

| Id | Severity | Defect | Proposed fix |
|---|---|---|---|
| S1-1 | Low | Only the `home` row of a game makes a game row. A game with only an away row, or labelled `neutral`, is dropped without notice (S2 then reports `PT_NO_FEED_ROW`) | fall back to the first row per `game_id` |
| S1-2 | Low | Duplicate input rows give duplicate game rows; S2 keeps the last | `unique_by(.game_id)` |
| S1-3 | Low | `ot_risk` is `BASE` for any non-NCAAB sport that has a spread (an NHL row returned `BASE`), though only basketball has a measured table | `NA` unless the sport is NBA or NCAAB |
| S1-4 | Low | A row with `leak_ok: false` is still classed; the flag is only passed through | set both classes to `NA` when `leak_ok != true` |
| S1-5 | Low | Stale windows still get a class (11 of the 12 Dec 27 NBA rows are `OK_STALE`); only `source_status` says so | add `stale: true` and let S2 print it in `PT_PACE_FLAG_INFO` |
| S1-6 | Info | Boundaries: percentile exactly 0.3333 or 0.6667 is `MID`; a spread of exactly 3 is `MID` and exactly 13 is `LO`. Same cuts as passes p02 and p10 | none |
| S1-7 | Info | The reference tail counts (328 and 1,730 games) are constants in the program | read them from `out_p02_*.json` when the stage is next rebuilt |

## 6. Python port

`cla348_legrules.py` and `test_cla348_legrules.py` were written against the v2 jq text and **never executed**. The port mirrors defects D1 to D3 on purpose so that `EdgeParity` can pass against `edge_expected_v2.jsonl`; fix the jq and the port together. Points where the port could disagree with jq and that the tests should settle first: rounding of `top_game_risk_share` and `dollars_leg_share` at the fourth decimal, the order of equal-dollar rows in `exposure` (both sorts are stable over game ids in ascending order), and integer versus float printing of `wave_dollars` (the tests compare numbers, not text).
