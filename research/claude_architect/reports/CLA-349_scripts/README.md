# CLA-349 scripts: possession-type leg-selection rules (catalog row NCAAB-06, NBA legs)

Built 2026-12-27. Run from the repo root. Everything here reads JSON extracts from earlier briefs (`CLA-254_scripts/`, `CLA-163_scripts/`) and, for the ticket lint, the **pre-bet fields only** of `data/real_bets/2026-12-27_D27_PROT_*.json` (ticket, stake, target multiple, leg ticker, sport, kind, series, side, player, team, game key, ask, bid, protected). No game result from Dec 27 or later was read. No SQLite, no parquet, no network, no production file, no git.

Research and shadow output only. Every row of the shadow file carries `action: "none"`, `p_adj: 0`, `stake_usd: 0`.

## What ran and what did not

| File | Executed? | How |
|---|---|---|
| `programs/a1_cells.jq` … `programs/l2_exposure.jq` (12 files) | Yes, as inline one-line `jq` programs | `jq -f` is refused in the worker session, so each file is the program body that ran, saved with a line break after each `def`. To re-run one, join its lines and paste the body inside single quotes |
| `stage_rules349.jq` | Yes, inline (three times: fixture, feed-only fixture, real Dec 27 tickets) | Same convention. The file is a re-typed copy of the executed one-liner with line breaks added; if it ever disagrees with a golden in `tests/`, the golden is right |
| `tests/assertions.cmd.txt` | Yes: **38 of 38** assertions pass | The command line exactly as it ran |
| `ptype_rules349.py`, `test_ptype_rules349.py` | **No, never executed** | `python3` is refused in the worker session. Port of the stage plus a unittest that compares it with the jq goldens in `tests/`. Run `python3 -m unittest test_ptype_rules349 -v` from this folder first |

## Files

| File | Rows | Content |
|---|---:|---|
| `res_a1_cells.jsonl` | 44 | Tracked NBA legs (Dec 3–25, quote under 5c, ask 0.85–0.99) by side, ask band and possession-type cell: hit rate, ask, mid, game-clustered z against ask and mid, Brier of mid and ask, early/late split, expanding-window shift test against the mid (`wf_d`, `wf_z`) |
| `res_a2_pairs.jsonl` | 18 | Same-game pair dependence of 85c+ legs, one leg per player-game-side: standardised-residual correlation `rho` with game-clustered SE, observed and expected co-misses, by same/opposing team and possession-type class |
| `res_a3_totals.jsonl` | 4 | NBA total and margin tail events by expanding tercile of expected game transition share (205 games with 60+ prior games) |
| `res_a3b_totals_halves.jsonl` | 6 | The same tiers split into Nov 8–Dec 1 and Dec 2–25 |
| `res_a4_breakout.jsonl` | 30 | Points breakouts (threshold at 1.25×, 1.4×, 1.6× the player's scoring average) against the Kalshi mid, by cell |
| `res_a5_prot.jsonl` | 68 | `*PROT` YES legs by ask band and cell: tracked Dec 21–25 and placed Dec 26 |
| `res_a6_dabble.jsonl` | 14 | Graded Dabble NBA legs with features (236), by side and cell, against the engine probability |
| `res_a7_postmortem.jsonl` | 3 lines | CLA-254 post-mortem tags on unseen slates: by tag, flagged versus unflagged, feed status |
| `res_a8_prot_trdep.json` | 1 | `*PROT` YES legs at 0.80–0.96 ask on transition-dependent scorers versus the rest: by date, stat, player, scoring tier; clustered contrast |
| `res_a9_plain_yes_trdep.jsonl` | 14 | The same contrast on plain-series YES legs (Dec 3–25) |
| `res_l1_ticket_lint_dec27.jsonl` | 7 | First-pass lint of seven Dec 27 tickets (superseded by the stage; see defects) |
| `res_l2_exposure_dec27.json` | 1 | Dollar exposure of the 15 Dec 27 Protected tickets to transition-dependent scorers |
| `shadow_rules349_2026-12-27.jsonl` | 1,023 | Stage output, schema `cla349.ptype_rules.v1`: 1,007 leg rows, 15 ticket rows, 1 slate row |
| `tests/fixture_in.jsonl` | 10 | 9 synthetic feed rows (one on another slate, one team row) and one 16-leg ticket that fires every rule code and verdict |
| `tests/fixture_feed_only.jsonl` | 2 | Feed rows with no ticket (empty-slate guard) |
| `tests/out_fixture.jsonl`, `tests/out_feed_only.jsonl` | 18, 1 | jq stage output on the fixtures: the goldens |

## Run order

```
R=research/claude_architect/reports   (type the paths out; shell variables are refused)

jq -s -c '<a1_cells>'            $R/CLA-254_scripts/legs254.jsonl   > $R/CLA-349_scripts/res_a1_cells.jsonl
jq -s -c '<a2_pairs>'            $R/CLA-254_scripts/legs254.jsonl   > .../res_a2_pairs.jsonl
jq -s -c '<a3_totals_tiers>'     $R/CLA-163_scripts/nba_gf163.jsonl > .../res_a3_totals.jsonl
jq -s -c '<a3b_totals_halves>'   $R/CLA-163_scripts/nba_gf163.jsonl > .../res_a3b_totals_halves.jsonl
jq -s -c '<a4_breakout>'         $R/CLA-254_scripts/legs254.jsonl   > .../res_a4_breakout.jsonl
cat $R/CLA-254_scripts/prot254.jsonl $R/CLA-254_scripts/fwd26_254.jsonl | jq -s -c '<a5_prot_cells>' > .../res_a5_prot.jsonl
jq -s -c '<a6_dabble>'           $R/CLA-254_scripts/dabble254.jsonl > .../res_a6_dabble.jsonl
jq -s -c '<a7_postmortem>'       $R/CLA-254_scripts/postmortem_ptype_unseen_dec22_23_26.jsonl > .../res_a7_postmortem.jsonl
cat $R/CLA-254_scripts/prot254.jsonl $R/CLA-254_scripts/fwd26_254.jsonl | jq -s -c '<a8_prot_trdep>' > .../res_a8_prot_trdep.json
jq -s -c '<a9_plain_yes_trdep>'  $R/CLA-254_scripts/legs254.jsonl   > .../res_a9_plain_yes_trdep.jsonl
cat $R/CLA-254_scripts/shadow_ptype_2026-12-27_28.jsonl data/real_bets/2026-12-27_D27_PROT_{A_50X,A_100X,A_250X,A_500X,A_1000X,C90_100X,C90_1000X}.json (seven explicit paths) | jq -s -c '<l1_ticket_lint>' > .../res_l1_ticket_lint_dec27.jsonl
cat $R/CLA-254_scripts/shadow_ptype_2026-12-27_28.jsonl data/real_bets/2026-12-27_D27_PROT_*.json | jq -s -c '<l2_exposure>'    > .../res_l2_exposure_dec27.json
cat $R/CLA-254_scripts/shadow_ptype_2026-12-27_28.jsonl data/real_bets/2026-12-27_D27_PROT_*.json | jq -s -c '<stage_rules349>' > .../shadow_rules349_2026-12-27.jsonl
jq -s -c '<stage_rules349>' .../tests/fixture_in.jsonl        > .../tests/out_fixture.jsonl
jq -s -c '<stage_rules349>' .../tests/fixture_feed_only.jsonl > .../tests/out_feed_only.jsonl
(then paste tests/assertions.cmd.txt)
```

The stage's slate date is the literal `"2026-12-27"` at the top of the program; change it there for another slate.

## Stage: rule codes and verdicts

Inputs: possession-type feed rows (`cla254.ptype.v1`, `kind: "player"`, the slate) and ticket objects with a `legs` array. Only NBA player props are joined to the feed (by `name_key`); every other leg gets `module: "NA"`.

| Code | Fires when | Verdict |
|---|---|---|
| `H1_YES_PROP_NOT_PROT` | player prop, side yes, and `protected` is not true or the series does not end in `PROT` | `BLOCK_HARD` |
| `H2_SPORT_OUT_OF_SCOPE` | sport not in NBA, NFL, NHL, NCAAF, MLB (so NCAAB blocks) | `BLOCK_HARD` |
| `S1_TRDEP_PROT_UNDER_96` | NBA player prop, side yes, ask under 0.96, feed flags contain `TR_DEP_HI` | `VETO_SHADOW` |
| `S2_TRDEP_TEAM_CLUSTER` | an S1 leg whose ticket holds an S1 leg of a different player on the same feed team | adds to an S1 leg |
| `S2B_TRDEP_PLAYER_STACK` | the same player holds two or more S1 legs in the ticket | adds to an S1 leg |
| `W1_WIDE_QUOTE` | ask − bid, rounded to 4 decimals, is 0.05 or more | `WARN` |
| `W2_FEED_MISSING` | NBA player prop whose feed status is anything but `OK` or `OK_STALE` (`NO_ROW`, `THIN`, `NO_HISTORY`), or `leak_ok` is not true | `WARN` |
| `W3_PLAYER_NO_CEILING` | player prop, side no | `WARN` |

Precedence: `BLOCK_HARD`, then `VETO_SHADOW`, then `WARN`, else `PASS`. Ticket row: `S3_TRDEP_TICKET_CAP` when the ticket holds more than one S1 leg. Slate row: `S4_TRDEP_SLATE_USD_CAP` lists S1 players whose tickets carry more than 20% of the slate's dollars.

Ticket-row audit numbers: `exp_miss_ask` = Σ(1 − ask), `exp_miss_mid` = Σ(1 − mid), `exp_miss_shadow` uses, on NBA `*PROT` YES legs, ask + shift (0 at 96c+, −0.075 at 90–95c, −0.032 below 90c, −0.19 on S1 legs, clamped to 0.001–0.999) and the ask on every other leg; `value_ratio_shadow` = Π (shifted probability / ask) over NBA `*PROT` YES legs. These are audit numbers, not prices.

## Golden values

Re-runs of A2, A3, A3b, A6, A7, A8, A9, L1 and L2 reproduced the first outputs exactly.

Stage on the 15 Dec 27 Protected tickets ($41.7591 staked):

| Check | Value |
|---|---|
| Rows: leg / ticket / slate | 1,007 / 15 / 1 |
| Leg verdicts: PASS / WARN / VETO_SHADOW / BLOCK_HARD | 802 / 130 / 75 / 0 |
| Rule hits: S1 / S2 / S2B / W1 / W2 / W3 / H1 / H2 | 75 / 24 / 2 / 111 / 45 / 0 / 0 / 0 |
| NBA player-prop feed status: OK / OK_STALE / THIN / NO_HISTORY / NO_ROW | 615 / 18 / 26 / 19 / 0 |
| NBA `*PROT` YES legs at 96c+ / below | 36 / 642 |
| Ticket verdict: S3 / OK | 14 / 1 (`D27_PROT_B_50X`) |
| S4 list (share over 20%) | Daniss Jenkins 76.5%, Giannis Antetokounmpo 64.8%, Duncan Robinson 56.4%, VJ Edgecombe 42.0%, Ayo Dosunmu 42.0%, Jake LaRavia 42.0%, Luguentz Dort 33.8%, Tyrese Maxey 33.7%, Devin Vassell 33.7%, AJ Dybantsa 31.6% |

| Ticket | Legs | S1 legs | `value_ratio_shadow` | `exp_miss_ask` | `exp_miss_mid` | `exp_miss_shadow` |
|---|---:|---:|---:|---:|---:|---:|
| A_50X | 39 | 2 | 0.1279 | 4.00 | 4.535 | 5.782 |
| A_100X | 45 | 2 | 0.1080 | 4.68 | 5.380 | 6.612 |
| A_250X | 59 | 5 | 0.0282 | 5.96 | 6.910 | 9.019 |
| A_500X | 68 | 4 | 0.0557 | 7.98 | 8.905 | 10.420 |
| A_1000X | 73 | 5 | 0.0695 | 9.82 | 10.775 | 11.986 |
| B_50X | 38 | 1 | 0.2227 | 3.97 | 4.490 | 5.284 |
| B_100X | 45 | 3 | 0.1113 | 4.76 | 5.380 | 6.636 |
| B_250X | 56 | 6 | 0.0509 | 5.91 | 6.700 | 8.420 |
| B_500X | 76 | 9 | 0.0047 | 7.55 | 8.890 | 12.106 |
| B_1000X | 88 | 7 | 0.0063 | 9.80 | 11.085 | 14.073 |
| C90_50X | 46 | 2 | 0.0964 | 4.03 | 4.640 | 6.060 |
| C90_100X | 57 | 3 | 0.0391 | 4.81 | 5.575 | 7.630 |
| C90_250X | 77 | 6 | 0.0065 | 6.20 | 7.310 | 10.565 |
| C90_500X | 116 | 9 | 0.0004 | 8.55 | 10.340 | 15.435 |
| C90_1000X | 124 | 11 | 0.0001 | 9.55 | 11.380 | 17.265 |

Fixture: 16 legs → BLOCK_HARD 2, VETO_SHADOW 5, WARN 4, PASS 5; S1 5, S2 3, S2B 2, W1 2, W2 3, W3 1, H1 1, H2 1; tiers 1 / 5 / 2 / 1; `exp_miss` 1.42 / 1.62 / 2.552; `value_ratio_shadow` 0.2466 (all checked by hand before the run).

## Defects found while packaging

- **Diacritics break the name join.** The first-pass lint (`l1`, `l2`) builds the key with `ascii_downcase | gsub("[^a-z]";"")`, which turns "Nikola Jokić" into `nikolajoki`. Four players on the Dec 27 tickets (Jokić, Topić, Vučević, Niederhäuser; 17 leg rows) found no feed row, so L1's `matched` is one or more short per ticket and its `late_under96` misses Jokić and Vučević legs. None of the four is `TR_DEP_HI`, so the S1 count (75) and the dollar exposures are unchanged. The stage transliterates by code point first (`tl`); with it every NBA player prop finds a feed row.
- **`NO_HISTORY` passed silently.** The feed has a fourth status, `NO_HISTORY` (19 leg rows), which has no flags and so can never fire S1. `W2_FEED_MISSING` now fires on any status other than `OK` / `OK_STALE`: 45 legs (26 `THIN` + 19 `NO_HISTORY`). The rule as first specified (`NO_ROW`, `THIN` or a failed leak check) would flag only the 26 `THIN` legs once the name join is fixed.
- **L1 team clusters on the C90 tickets are spurious.** Those receipts carry no `player_team`, so L1 grouped every `TR_DEP_HI` player under a null team. The stage clusters on the feed team: C90_100X has one cluster (DET), C90_1000X two (DET, PHI).
- **Exact 5c widths.** `(side_ask - side_bid) >= 0.05` on raw floats catches 74 of the 111 legs that are 5c or wider; 37 legs sit at exactly 5c and compare as 0.0499…. The receipts' own `spread` field is already rounded, so L1's `wide5` counts are right; the stage rounds to 4 decimals.
- `a1`: cells where every leg hit (the two `TRDEP_x_ENVLO` cells, 7 to 26 legs on 5 to 9 games) show z of 15 to 45 because the clustered variance collapses. Ignore z in any cell under 100 legs or 20 games.
- `a8`: the contrast z (−2.40) treats the two groups as independent although they share games, and the tracked rows key players by Kalshi code while the Dec 26 rows use full names, so `td_players` lists 30 keys for fewer people.

## Traps met (shell checker and jq)

- The bare word `env` anywhere in a program (a key, a field such as `.env`, or a string that begins `ENV_`) gets the command refused; four versions of the pair program failed on it. Use `tier`, `TRHI`.
- Also refused: the sequence `*(` (write `(1-$m) as $q | $q*$m`), a spaced ` < ` or ` > ` comparison, `jq -f`, shell variables, apostrophes inside a program. `cmd > file && cat file` works.
- Earlier briefs saw one command of about 20,000 characters fail to parse; the 6,400-character stage was run once per call here.
- `test("PROT$")` on a null series errors; two NFL game-total legs have `series: null`. Guard with `(.series // "")`.
- `select(.x <= k)` passes rows where `.x` is missing; guard nulls before any `<=`.
- jq `round` is half away from zero; Python `round` is half to even. The port uses `floor(|x| + 0.5)`.
