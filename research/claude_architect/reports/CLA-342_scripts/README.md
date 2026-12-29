# CLA-342 scripts

Shadow-only research files. Nothing here places a bet or changes live code. No file reads a settlement or outcome for a game on December 27, 2026 or later.

## Files

| File | What it is |
|---|---|
| `stage_rt_ticket_rules.jq` | Ticket stage as run on December 27 (one line). Feed rows plus ticket rows in, one `cla342.ticket.v1` row per ticket out. |
| `stage_e_exposure.jq` | Exposure stage as run on December 27. Ticket-stage rows in, one `cla342.exposure.v1` object out. |
| `stage_rt_ticket_rules_fixed.jq`, `stage_e_exposure_fixed.jq` | Corrected stages (`stage_rev: "fixed1"`). The originals are unchanged. |
| `stage_d_sliplint.jq`, `slip_example_*.json`, `sliplint_examples.jsonl` | Dabble slip lint (main thread; not covered here). |
| `pass_A` … `pass_G_*.jq` | Analysis passes A, A2, B, C (corrected team codes), D, E, F, G. Three comment lines (purpose, input, output), then the program on one line. |
| `res_*.json`, `res_A_pair_dependence.jsonl` | Stored outputs of the passes. |
| `tickets_in_20261226.jsonl`, `tickets_in_20261227.jsonl` | Placed tickets per receipt date, from `../CLA-335_scripts/tickets335.jsonl`. |
| `shadow_cla342_tickets_<date>.jsonl`, `shadow_cla342_exposure_<date>.json` | Original stages on real tickets. |
| `shadow_cla342_*_fixed.*` | Corrected stages on the same inputs. |
| `tests/feed_fixture.jsonl`, `tests/tickets_fixture.jsonl` | Synthetic feed (18 rows) and 7 tickets covering every flag, watch and pair type. |
| `tests/tickets_fixture_nullquote.jsonl` | 3 extra tickets (null quote, null stake, off-slate game) for the corrected stage only; the original stage errors on the null quote. |
| `tests/expected_tickets.jsonl`, `tests/expected_exposure.json` | Original stages on the two main fixtures. |
| `tests/expected_tickets_fixed.jsonl`, `tests/expected_exposure_fixed.json` | Corrected stages on all three fixture files (10 tickets). |
| `cla342_rules.py`, `test_cla342_rules.py` | Python port of the corrected stages and its unit test. **Never run.** |

## Run commands

Outside this runner (`S247` is `../CLA-247_scripts`):

```
cat S247/shadow_nhl09_20261227.jsonl tickets_in_20261227.jsonl | jq -c -n -f stage_rt_ticket_rules.jq > shadow_cla342_tickets_20261227.jsonl
jq -s -c -f stage_e_exposure.jq shadow_cla342_tickets_20261227.jsonl > shadow_cla342_exposure_20261227.json
jq -c 'select(.d == "2026-12-26" and .placed == true)' ../CLA-335_scripts/tickets335.jsonl > tickets_in_20261226.jsonl
```

Inside the research runner `jq -f` is refused: paste the single program line between single quotes in place of `-f <file>`. For a pass file, paste its last line. Fixtures: `cat tests/feed_fixture.jsonl tests/tickets_fixture.jsonl | jq -c -n '<stage>'`.

Python (untested): `python3 cla342_rules.py tickets --feed FEED.jsonl --tickets T1.jsonl [T2.jsonl] > out.jsonl`, `python3 cla342_rules.py exposure --in out.jsonl > exposure.json`, `python3 -m unittest test_cla342_rules`.

## Ticket-row input contract

One JSON object per line: `tag` (string; rows with a null tag are ignored), `d` (receipt date, `YYYY-MM-DD`), `stake` (dollars), `tgt` (target multiple), `n` (leg count), `pp` (Protected Picks on), `placed`, `legs` (list of `{t, side, sa, sb}`: ticker, `yes`/`no`, ask and bid for that side in dollars). Feed rows are CLA-247 rows with `schema == "cla247.nhl09.v1"`.

## What ran and what did not

- Original stages rerun on December 27 inputs: both outputs byte-identical (`cmp`) to the stored files. Both saved stage files are byte-identical to the programs that ran; the same holds for the two corrected files.
- December 26 rebuilt on all 36 placed tickets ($171.68; 17 with NHL legs; 47 distinct legs; no exposure flag).
- Fixtures: both original and corrected stages ran; expected outputs saved.
- Passes E, F and G rerun with the saved program text: byte-identical to `res_E`, `res_F`, `res_G`. Passes A, A2, B, C and D were saved from the commands as run and were not rerun during packaging.
- Python port and its test: never run (python3 is refused here).
- `analysis_passes.md` was not written by the packaging step (the write was refused); the pass programs are in the `pass_*.jq` files. `analysis_passes_main.md` is the main thread's own file and was not checked here.

## Defects in the original stages

1. Player key misses accented names: Kalshi tokens drop accented letters, the feed key folds them (5 of 299 real December 26 tickers miss).
2. A key shared by two players on one team silently resolves to the last feed row (real case: `DETAJOHANSSON`).
3. Every unmatched player gets group `UNK:U`, so two unknown players raise a false `L3` stack.
4. Series class by substring: `KXNHL1PTOTAL` and `KXNHL1PSPREAD` are typed as full-game legs; a non-NHL series containing `PTS`, `GOAL` or `AST` becomes a player leg and raises a false `L1`.
5. A null ask or bid stops the stage with an error.
6. `team_edge` and `w3` are looked up by team alone, so a leg on a game outside the feed slate gets another matchup's edge.
7. `slate` is the receipt date, not the game date: six December 27-game legs sit under December 26.
8. `L8_PROTECTED_PICKS_OFF` also fires on tickets with no NHL leg (22 tickets on December 26).
9. Exposure stage errors on empty input or a null stake, and reports only the first ticket's ask when asks differ.
10. Pair table gaps (not errors): moneyline pairs, `TT-`, `TO+`, `PL+` and two-team `PL-` pairs are all `UNMEASURED`.
11. Pass B counts an exact 5c quote as tight (`< 0.0501`); the ticket stage and CLA-247 count it as wide.

## Real-output values that changed (original to corrected)

December 26: 1 of 36 tickets. `D26LATE_BIG_PROT_5`, three legs on December 27 games that had been scored against the December 26 feed:

| Leg | `team_edge` | `w3` |
|---|---|---|
| `KXNHLSPREAD-26DEC27BOSNJ-BOS3` | −0.0294 → null | FLAT → null |
| `KXNHLSPREAD-26DEC27OTTNYI-NYI3` | 0.0294 → null | FLAT → null |
| `KXNHLSPREAD-26DEC27EDMCBJ-CBJ3` | −0.0024 → null | FLAT → null |

December 27: 0 of 28 tickets. No flag, verdict, watch count, pair type or stack changed on either date. The corrected outputs also carry new fields (`stage_rev`, `gd`, `team_in_feed`, `feed_match`, `non_nhl_legs_skipped`, `legs_off_feed`; exposure adds `tickets_with_nhl`, `dollars_with_nhl`, `ask_min`, `ask_max`).

## Traps

- Receipt date and game date differ on late tickets; use `gd` from the corrected stage.
- Kalshi team codes: LAK is `LA`, NJD `NJ`, SJS `SJ`, TBL `TB`.
- `tickets335.jsonl` holds 3 unplaced rows with null tag, date, stake and quotes.
- One runner command must stay under about 10,000 characters; the corrected ticket stage is 7,392.
