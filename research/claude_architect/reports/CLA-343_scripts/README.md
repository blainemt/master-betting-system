# CLA-343 scripts: empty-net leg-selection rules (NHL-10)

Built December 27, 2026 by the CLA-343 worker and its packaging fork. Research only: nothing here places bets, edits production code or opens a SQLite database. Every `.jq` file holds one single-line program body. `jq -f` is refused in this runner, so each program was run by pasting its body inline between single quotes; the command lines below show the inputs in order. `R` stands for `/workspace/master-betting/research/claude_architect/reports`.

## What ran and what did not

- Ran (inline jq): every `an_*.jq` and `build_g343.jq` program (by the main thread, before the fork), and `stage_rules343.jq` on the real December 27 receipts extract and on the fixture (by the fork).
- Did not run: `cla343_rules.py`. `python3` is refused in this runner, so the port is unexecuted and untested. Treat `stage_rules343.jq` and `tests/expected_fixture.jsonl` as the reference.
- December 27 files were read for pre-bet fields only (tag, stake, leg count, target multiple, ticker, side, ask, bid, title). No settlement, fill, payout or balance field of a December 27 file was read. No December 27 game outcome is used anywhere.

## Files

| File | Rows | What it is |
|---|---|---|
| `g343.jsonl` | 611 | Game table, Sep 29 to Dec 26: `id, d, st, h, a, hs, vs` (official final, shootout goal included), `he, ve` (empty-net goals scored by home / visitor), `hp, vp` (own-goalie-pulled seconds), `len, ot, so`. Built from `CLA-248_scripts/stage1b_box_states.jsonl`. |
| `real057_nhl.jsonl` | 331 | NHL game-line rows (`KXNHLSPREAD`, `KXNHLTOTAL`, `KXNHLGAME`) of `CLA-057_scripts/dataset_a_dedup.jsonl` (settled Kalshi contracts, Oct 13 to Dec 22; 205 carry an ask). |
| `real057_graded.jsonl` | 331 | The same contracts graded from the box score: `cls, side, ask, y, win, win_cf` (outcome with empty-net goals removed), `en_goals`. Box grade equals the ledger grade on 331 of 331. |
| `tickets343.jsonl` | 65 | Pre-bet NHL leg fields from `data/real_bets/2026-12-26_*.json` and `2026-12-27_*.json`: `tag, d, stake, n, placed, live, pp, tgt, legs[{t, side, sa, sb, ya, yb, title, gt}]`. Three files have no slate date and are unplaced. |
| `tickets343.err` | 0 | stderr of the extract (empty). |
| `d26_graded.jsonl` | 39 | December 26 ticket legs on game-line series graded from the box, with the empty-net counterfactual; 6 rows on December 27 games are marked `sealed_or_nojoin` and carry no outcome. |
| `res_A_structural.json` | 1 | Empty-net dependence by leg class (margin, team total, game total), all games and two date blocks. |
| `res_B_real_legs.json` | 1 | Settled real legs by class and side: ask, hit, game-clustered SE, misses made by empty-net goals. |
| `res_C_pairs.json` | 1 | Same-game pair dependence (phi) with and without empty-net goals. |
| `res_D_moneyline.json` | 1 | Favourite and underdog margin rates by moneyline bucket (150 games, Nov 27 to Dec 26) and the transition from the margin without empty-net goals to the final margin. |
| `res_E_walkforward_haircut.json` | 1 | Chronological test of a class haircut on settled NO-spread legs (three nested cut dates) and hit rate by ask band. |
| `shadow_cla343_20261227.jsonl` | 83 | Rule-stage output for the 28 placed December 27 tickets: 43 `cla343.leg.v1` rows, 28 `cla343.ticket.v1` rows, 12 `cla343.exposure.v1` rows (7 legs, 5 games). Pre-bet only. |
| `stage_rules343.jq` | | The rule stage (leg tagger, ticket lint, exposure ledger). The slate date `"2026-12-27"` near the start is the single literal to change. |
| `tests/fixture_tickets.jsonl` | 4 | Hand-made tickets dated 2099-01-01: clean; NO on a 1.5 spread; both teams NO-spread in one game; NO spread plus same-side team total with a wide quote. |
| `tests/expected_fixture.jsonl` | 19 | Stage output on the fixture (7 leg, 4 ticket, 8 exposure rows), produced by running the stage with the slate literal set to `"2099-01-01"`. |
| `cla343_rules.py` | | Plain-Python port of the stage. Never executed. |
| `build_g343.jq`, `an_*.jq` | | Program bodies, see below. |

## Command lines

Paste the body of the named file in place of `<file>`.

```
jq -c '<build_g343.jq>' R/CLA-248_scripts/stage1b_box_states.jsonl > R/CLA-343_scripts/g343.jsonl
jq -s -c '<an_A_structural.jq>' R/CLA-343_scripts/g343.jsonl > R/CLA-343_scripts/res_A_structural.json

grep -E "KXNHL(SPREAD|TOTAL|GAME)-" R/CLA-057_scripts/dataset_a_dedup.jsonl > R/CLA-343_scripts/real057_nhl.jsonl
cat R/CLA-343_scripts/g343.jsonl R/CLA-343_scripts/real057_nhl.jsonl | jq -s -c '<an_B_grade_real.jq>' > R/CLA-343_scripts/real057_graded.jsonl
jq -s -c '<an_B_summary.jq>' R/CLA-343_scripts/real057_graded.jsonl > R/CLA-343_scripts/res_B_real_legs.json

jq -s -c '<an_C_pairs.jq>' R/CLA-343_scripts/g343.jsonl > R/CLA-343_scripts/res_C_pairs.json

cat R/CLA-343_scripts/g343.jsonl R/CLA-073_scripts/nhl_espn_odds.jsonl | jq -s -c '<an_D_moneyline.jq>' > R/CLA-343_scripts/res_D_moneyline.json

jq -s -c '<an_E_walkforward_haircut.jq>' R/CLA-343_scripts/real057_graded.jsonl > R/CLA-343_scripts/res_E_walkforward_haircut.json

cat /workspace/master-betting/data/real_bets/2026-12-26_*.json /workspace/master-betting/data/real_bets/2026-12-27_*.json | jq -c '<an_T_tickets_extract.jq>' > R/CLA-343_scripts/tickets343.jsonl 2> R/CLA-343_scripts/tickets343.err
jq -s -c '<an_T_d27_summary.jq>' R/CLA-343_scripts/tickets343.jsonl

cat R/CLA-343_scripts/g343.jsonl R/CLA-343_scripts/tickets343.jsonl | jq -s -c '<an_F_d26_grade.jq>' > R/CLA-343_scripts/d26_graded.jsonl
jq -s -c '<an_F_d26_summary.jq>' R/CLA-343_scripts/d26_graded.jsonl

jq -s -c '<stage_rules343.jq>' R/CLA-343_scripts/tickets343.jsonl > R/CLA-343_scripts/shadow_cla343_20261227.jsonl
jq -s -c '<stage_rules343.jq with "2099-01-01">' R/CLA-343_scripts/tests/fixture_tickets.jsonl > R/CLA-343_scripts/tests/expected_fixture.jsonl
```

`an_T_d27_summary.jq` and `an_F_d26_summary.jq` print to the terminal; their output was not saved to a file. The `an_T_tickets_extract.jq` program selects leg fields by name and never reads fills, balances or settlement fields of the receipts.

## Rule stage `stage_rules343.jq`

Input: `tickets343.jsonl` rows (slurped). Rows with `d` equal to the slate literal and `placed == true` are processed.

Leg row (`cla343.leg.v1`): `schema, slate_date, ticket_tag, stake, ticker, side, series, game_key, team, rung, cls, en_class, en_made_share, side_ask, side_bid, mid, quote_width, beneficiary, flags, verdict`.

- `rung` is the integer in the last ticker segment (`BOS3` is "wins by over 2.5", `NJ2` is "over 1.5 goals", total `10` is "over 9.5").
- `en_class`: `KXNHLSPREAD` is `EN_MARGIN`, `KXNHLTEAMTOTAL` is `EN_TEAMTOTAL`, `KXNHLTOTAL` is `EN_TOTAL`, `KXNHLGAME` is `EN_NEUTRAL`, anything else is `SKATER`.
- `en_made_share` is the share of the YES outcome that needed an empty-net goal in `res_A_structural.json` (spread 2: 0.2521, 3: 0.3786, 4: 0.2596, 5: 0.0789, 6 and up: 0; team total 3: 0.0401, 4: 0.1332, 5: 0.2609, 6: 0.2583; game total 6: 0.1226, 7: 0.1361, 8: 0.1728, 9: 0.1518, 10: 0.1875, 11: 0.1429; moneyline 0; anything else null).
- `beneficiary` is the team the leg needs to do well: NO spread on T gives the other team, YES spread on T gives T, YES team total on T gives T, NO team total on T gives the other team, YES moneyline on T gives T (NO gives the other team), totals and skater legs give null.
- Leg flags: `W2_NO_ANCHOR` (NO on a 1.5 spread; veto), `YES_SPREAD` (any YES spread; veto), `WIDE_QUOTE` (ask minus bid above 0.0501; veto), `NO_BID` (warn), `EN_RUNG_W3` (NO on a 2.5 spread; warn), `MID_UNDER_90` (spread or team-total leg with mid under 0.8999; warn).

Ticket row (`cla343.ticket.v1`): `schema, slate_date, ticket_tag, stake, target_multiple, n_legs, nhl_legs, en_margin_legs, games[{game_key, legs, same_family, opposed_spread, total_with_teamtotal_yes}], flags, verdict`. Ticket flags: `SAME_FAMILY` (two or more legs in a game with the same beneficiary; warn), `OPPOSED_SPREAD` (NO-spread legs on both teams of a game; veto), `TOTAL_VS_TEAMTOTAL` (NO game total with YES team total in the same game; warn), `GAME_LEG_CAP` (more than two legs in one game; warn). The verdict is the worst of the ticket flags and the leg verdicts. A ticket with no NHL legs gets a PASS row.

Exposure row (`cla343.exposure.v1`): `schema, slate_date, kind` (`leg` or `game`), `key` (`ticker|side` or game key), `tickets, stake, slate_stake, share, over_cap`. `slate_stake` is the stake of all placed tickets on the slate ($80.8797 on December 27). `over_cap` is true when the share is above 0.25 or the leg or game sits on more than 10 tickets.

## Stage results on December 27 (pre-bet)

- 43 leg rows, all WARN: `EN_RUNG_W3` on 35, `MID_UNDER_90` on 43. No veto flag fired.
- 28 ticket rows: 18 WARN (the tickets with NHL legs), 10 PASS (no NHL legs). No ticket-level flag fired; no ticket holds two NHL legs in one game.
- Exposure over the cap: `KXNHLSPREAD-26DEC27OTTNYI-NYI3|no` on 14 tickets, $39.30, 48.6% of slate stake; games `26DEC27BOSNJ` ($22.09, 27.3%) and `26DEC27COLANA` ($22.10, 27.3%); game `26DEC27OTTNYI` equals the single leg.

## Fixture results

- `FX_CLEAN` PASS; `FX_W2` VETO (`W2_NO_ANCHOR`, `MID_UNDER_90`); `FX_OPPOSED` VETO (ticket flag `OPPOSED_SPREAD`, both legs `EN_RUNG_W3`); `FX_FAMILY_WIDE` VETO (leg `WIDE_QUOTE`, ticket flag `SAME_FAMILY`).
- Exposure: `KXNHLSPREAD-99JAN01BOSNJ-BOS3|no` on 2 tickets at share 0.5 and game `99JAN01BOSNJ` at share 1.0 are over the cap; a share of exactly 0.25 is not.

## Known behaviours and caveats

- `MID_UNDER_90` fired on every one of the 43 real legs, so on December 27 it does not separate legs; it also fires on YES team-total legs, which have no structural share for rung 2 (`en_made_share` null) because `an_A_structural.jq` starts team totals at 3 goals.
- `an_C_pairs.jq`: the field `both_miss_one_en_goal_flips_both` counts double misses where both legs would have hit with all empty-net goals removed. It does not check that a single goal did it (18 games had two or more empty-net goals). The rows are team-games, two per game, so use 611 games for any standard error, and halve `both_miss` for the two symmetric pairs.
- `an_D_moneyline.jq`: `pf` is the raw implied probability of the favourite price, not de-vigged. The bucket named `px_110_139` is every favourite price from -100 to -139 (the filter is `px < 140`), so it also holds favourites priced between -100 and -109. All 163 odds rows join a game; 13 have no favourite price and are dropped, leaving 150.
- `an_E_walkforward_haircut.jq`: the three folds are nested (the test sets overlap). The first two training sets give the same haircut (-0.0471) by coincidence: residual sums -0.99 over 21 legs and -1.555 over 33 legs. By block the residual sum is -0.99 (21 legs), -0.565 (12), +0.52 (11), -2.71 (23).
- `an_F_d26_summary.jq`: the `tickets` field in `spread_no_uniq` is a constant 0 placeholder, not a count. `an_F_d26_grade.jq` assumes a team suffix that is not the home team is the visitor.
- `an_T_d27_summary.jq`: `bid_mean` treats a missing bid as 0; no December 27 NHL leg lacks a bid.
- Team codes: NHL `NJD, TBL, LAK, SJS` map to Kalshi and ESPN `NJ, TB, LA, SJ`; the other 28 codes are identical.

## Programs added by the main thread after the packaging fork (all ran inline)

- an_G_margin_model.jq: cat g343.jsonl ../CLA-073_scripts/nhl_espn_odds.jsonl | jq -s -c PROGRAM, output res_G_margin_model.json (report sections 4.5 and 4.8). It rebuilds the pool formula normal_margin_cover with SD 2.3 and scores it on the 150 games with a favourite price; the favourite probability is the raw implied price minus 0.022.
- an_P_pool27_extract.jq: cat data/prewarm_pool/pool_20261227T*.json | jq -c PROGRAM, output pool27_nhl_spread_pregame.jsonl (446 pre-game rows, 16 unique NHL spread legs; quotes and pool figures only, no outcomes). These rows are the frozen forward sample for test T1.
- an_P_pool27_summary.jq: jq -s -c PROGRAM pool27_nhl_spread_pregame.jsonl, printed (report section 4.6).
- an_A2_extras.jq: jq -s -c PROGRAM g343.jsonl, printed (team scores 2+, regulation one-goal games, pulled-goalie seconds; report sections 4.2 and 4.3).
- Policy note: the report sets the leg cap (C1) and the game cap (C2) both at 25 percent of slate stake, which is what the stage applies.
- an_G2_margin_model_317.jq: cat g343.jsonl ../CLA-339_scripts/gm339.jsonl | jq -s -c PROGRAM, output res_G2_margin_model_317.json (report section 4.5 larger sample and 4.8). Uses the no-vig home probability ph from the sibling game table (317 games with DraftKings closing moneylines; capture time not checked).
