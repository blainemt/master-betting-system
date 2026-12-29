# CLA-268 scripts: practical rule from the experiments (prototype)

Written 2026-12-27, about 9:00–9:30 AM PT, by a Claude Architect parallel worker and its fork. Research, spec and prototype only: nothing here opens a database, sends a quote request, places an order or edits production code.

**What ran and what did not.** Every number and every `.jsonl` output in this folder came from the single-line `jq` programs saved here as `.jq` files, pasted inline (this runner refuses `python3` and `jq -f`). `cla268_practical_rule.py` and `tests/test_cla268_practical_rule.py` were written against those programs and **have never been executed**. Run them before any use:

```
cd research/claude_architect/reports/CLA-268_scripts
python3 -I -B -m unittest discover -s tests
python3 -I -B cla268_practical_rule.py --selftest
```

The fixture tests assert equality (floats within 1e-4) with the jq outputs in `tests/expected_*.jsonl`. A failure there means the port is wrong, not the report.

## Files

| File | Rows | What it is |
|---|---|---|
| `stage1_leg_features.jq` | | Per-leg rule features and status. Input: CLA-262 stage-1 quote rows (`tk, sd, a, b, reasons, base, cls, unit, ladder, …`). Output schema `cla268.practical_rule.leg.v1` |
| `stage2_sequencer.jq` | | Independent-leg sequencer: safest rung per ladder, one leg per unit, one leg per game per ticket, 8 legs at most, 4 at least, $5.00 example stake. Output schema `cla268.practical_rule.ticket.v1` |
| `stage2b_addon_tiers.jq` | | Replay: add-on candidates by tier (new game, same game other player, same player other stat) against the best ticket of each slate |
| `stage3_requote_guard.jq` | | Re-quote guard (KEEP / RECHECK / DROP_ADD) over the GB-145 add-on observations, core sports only, time-interpolated base. Output schema `cla268.practical_rule.requote.v1` |
| `stage3b_requote_guard_same_read.jq` | | Same guard with the same-read control (quote ÷ posted product read in the same second). Written by the main thread |
| `stage4_ticket_audit.jq` | | Per-ticket pre-bet audit and post-mortem of real tickets. Output schema `cla268.practical_rule.audit.v1` |
| `stage4_ticket_postmortem.jq` | | Aggregate of the same audit by fold and by rule status |
| `replay_policies.jq`, `replay_metrics.jq` | | Build and score replay tickets (INDEP, SAMEGAME regrouping, TIGHTER rung) |
| `replay_variants.jq` | | Ticket size, padding and fixed-multiple variants of the sequencer |
| `bt_walkforward_calibration.jq` | | Walk-forward Brier of ask, mid and mid plus class offset on admitted legs |
| `dabble_slip_audit.jq` | | Slip-rule audit of the graded Dabble 16-leg slips |
| `prot_floor_bands.jq` | | Protected YES floors by ask band and date half |
| `stage1_legs_panel.jsonl` | 34,514 | Stage 1 over the Dec 3–26 leg panel (22 slates), graded |
| `replay_tickets.jsonl` | 537 | Replay tickets: Kalshi pool INDEP 214, SAMEGAME 213, TIGHTER 16; NCAAB pool INDEP 48, TIGHTER 46 |
| `shadow_legs_2026-12-27.jsonl` | 1,295 | Stage 1 over today's pre-tip quotes (6:08–8:13 AM PT), **ungraded** |
| `shadow_tickets_2026-12-27.jsonl` | 11 | Stage 2 over those legs, **ungraded**; the registered forward test |
| `shadow_requote_replay.jsonl` | 30 | Stage 3 over the in-scope GB-145 additions |
| `shadow_requote_replay_same_read.jsonl` | 30 | Stage 3b over the same additions. Written by the main thread |
| `shadow_ticket_audit_replay.jsonl` | 413 | Stage 4 audit of every fully priced real ticket, Sep 23 – Dec 26, with outcomes |
| `cla268_practical_rule.py` | | Python port: `parse_ticker`, `leg_features`, `addon_tier`, `sequence_tickets`, `requote_guard`, `audit_ticket`, CLI. **Never executed** |
| `tests/test_cla268_practical_rule.py` | | 27 unittest cases: fixture parity plus worked examples. **Never executed** |
| `tests/fixture_quotes.jsonl` | 57 | Today's quote rows for 3 NBA and 3 NHL games (27 ADMIT, 12 BELOW_BAND, 7 BLOCK, 6 PAD, 5 WIDE; 18 admitted units) |
| `tests/expected_stage1.jsonl`, `tests/expected_stage2.jsonl` | 57, 3 | jq stage 1 on the fixture, then jq stage 2 (three 6-leg tickets) |
| `tests/fixture_requote.jsonl`, `tests/expected_requote.jsonl` | 30, 30 | Reduced add-on observations and the jq guard rows |
| `tests/fixture_tickets.jsonl`, `tests/expected_audit.jsonl` | 29, 6 | Ticket-leg rows of six real tickets and their jq audit rows (1 PASS, 3 ADVISE, 2 BLOCK) |

## Inputs (read only)

| Path under `research/claude_architect/reports/` | Used for |
|---|---|
| `CLA-262_scripts/legs_panel.jsonl` | 34,514 quoted sides, Dec 3–26, with last pre-game bid and ask and outcome |
| `CLA-262_scripts/legs_d27.jsonl` | 1,295 pre-tip quotes for Dec 27 |
| `CLA-266_scripts/stage_a_rfq_marginal.jsonl` | 34 GB-145 add-on observations (30 on core sports) |
| `CLA-175_scripts/tl.jsonl` | 18,202 graded ticket-leg rows of 561 real tickets |
| `CLA-111_scripts/wf_slips.jsonl` | 78 Dabble 16-leg slips |

The ticker parse (sport, series, stat, unit, ladder, class) is done upstream by `CLA-262_scripts/stage1_vet.jq`; the Python file re-implements it in `parse_ticker`.

## Regenerating the outputs

Each program is one line. Paste the body of the named file between single quotes after the flags shown (or use `jq -f <file>` where that is allowed). Paths are relative to `research/claude_architect/reports/`.

| Output | Command |
|---|---|
| `CLA-268_scripts/stage1_legs_panel.jsonl` | `jq -c '<stage1_leg_features.jq>' CLA-262_scripts/legs_panel.jsonl` |
| `CLA-268_scripts/shadow_legs_2026-12-27.jsonl` | `jq -c '<stage1_leg_features.jq>' CLA-262_scripts/legs_d27.jsonl` |
| `CLA-268_scripts/shadow_tickets_2026-12-27.jsonl` | `jq -s -c '<stage2_sequencer.jq>' CLA-268_scripts/shadow_legs_2026-12-27.jsonl` |
| `CLA-268_scripts/replay_tickets.jsonl` | `jq -s -c '<replay_policies.jq>' CLA-268_scripts/stage1_legs_panel.jsonl` |
| replay tables | `jq -s -c '<replay_metrics.jq>' CLA-268_scripts/replay_tickets.jsonl` |
| variant table | `jq -s -c '<replay_variants.jq>' CLA-268_scripts/stage1_legs_panel.jsonl` |
| add-on tier table | `jq -s -c '<stage2b_addon_tiers.jq>' CLA-268_scripts/stage1_legs_panel.jsonl` |
| calibration tables | `jq -s -c '<bt_walkforward_calibration.jq>' CLA-268_scripts/stage1_legs_panel.jsonl` |
| `CLA-268_scripts/shadow_requote_replay.jsonl` | `jq -s -c '<stage3_requote_guard.jq>' CLA-266_scripts/stage_a_rfq_marginal.jsonl` |
| `CLA-268_scripts/shadow_ticket_audit_replay.jsonl` | `jq -s -c '<stage4_ticket_audit.jq>' CLA-175_scripts/tl.jsonl` |
| post-mortem tables | `jq -s -c '<stage4_ticket_postmortem.jq>' CLA-175_scripts/tl.jsonl` |
| protected-floor table | `jq -s -c '<prot_floor_bands.jq>' CLA-175_scripts/tl.jsonl` |
| Dabble table | `jq -s -c '<dabble_slip_audit.jq>' CLA-111_scripts/wf_slips.jsonl` |
| `tests/expected_stage1.jsonl` | `jq -c '<stage1_leg_features.jq>' CLA-268_scripts/tests/fixture_quotes.jsonl` |
| `tests/expected_stage2.jsonl` | `jq -s -c '<stage2_sequencer.jq>' CLA-268_scripts/tests/expected_stage1.jsonl` |
| `tests/expected_audit.jsonl` | `jq -s -c '<stage4_ticket_audit.jq>' CLA-268_scripts/tests/fixture_tickets.jsonl` |
| `tests/expected_requote.jsonl` | copy of `shadow_requote_replay.jsonl` |

Python equivalents once the tests pass: `python3 -I -B cla268_practical_rule.py --stage1 quotes.jsonl > legs.jsonl`, then `--stage2 legs.jsonl > tickets.jsonl` (add `--include-pad` for the accuracy-mode pool).

## Rule thresholds (identical in jq and Python)

| Name | Value | Meaning |
|---|---|---|
| Band | ask 85–99¢ (`0.8499`, `0.9901`) | `BELOW_BAND` / `ABOVE_BAND` outside it |
| Width | over 4¢ (`0.0401`) | `WIDE` |
| Cost ratio `kappa` | `ln(mid) / ln(ask) > 1.25` | `PAD` (a 98¢ ask over a 97¢ bid is 1.2532; 97¢ over 96¢ is 1.1697) |
| Protected floor | `*PROT` YES asked under 96¢ (`0.9599`) | `PROT_FLOOR_SOFT` |
| Hard blocks | non-core sport; YES player prop without `*PROT`; NO side of a protected series; NO side of a YES-only event; unknown family | `BLOCK` |
| Leg probability | `p_leg` = mid, clamped to 0.01–0.995; ask − 1¢ with no bid | |
| Maker check | ask 98.5¢ or more | `maker_check` true |
| Kalshi pool | status `ADMIT` and sport not NCAAB | `kalshi_ok` |
| Ticket | 8 legs at most, 4 at least, one per game, one per unit, safest rung only | |
| Miss budget | sum of `1 − p_leg` over 0.69 | flag `EXP_MISS_OVER_0.69` |
| Zones | posted under 25x / 100x / 1,000x / above; paid share 0.995 / 0.725 / 0.671 / 0.474 | from CLA-178 |
| Payout | `stake / (px × (1 + 0.07 × (1 − px)))`, `px = 1 / expected paid multiple`, dollars | fee rule from the CLA-080 note |
| Re-quote guard | `DROP_ADD` if the multiple falls or credit under 0.95; `RECHECK` if credit under 0.97 or the previous best maker is absent; else `KEEP` | credit = (multiple after ÷ before) ÷ (1 ÷ added asks) |
| Ledger audit (no bid stored) | YES prop without `*PROT` → `BLOCK_UNPROT`; under 85¢; over 99¢; protected floor under 96¢; 97.5¢+ → `PAD_NOBID`; else `ADMIT` | first match wins |

## Golden values

All from the jq runs of 2026-12-27.

| Quantity | Value |
|---|---|
| Stage 1 panel rows by status | ADMIT 10,115 (10,030 graded); PAD 4,155 (4,135 graded); WIDE 1,970; BELOW_BAND 11,848; BLOCK 6,424; NO_QUOTE 2; ABOVE_BAND 0; `kalshi_ok` 5,450 |
| Graded ADMIT legs | ask 0.903, `p_leg` 0.894, hit 0.894; Brier 0.0936 (mid), 0.0937 (ask); mean `kappa` 1.105 |
| Graded PAD legs | ask 0.970, `p_leg` 0.956, hit 0.959; mean `kappa` 1.632 |
| Replay, Kalshi pool, INDEP (8 legs) | 214 tickets, 17 dates, 1,522 legs; leg hit 0.920 against 0.915; wins 119 against 115.8 (mids) and 122.3 (asks); +1.5 pp (SE 3.2); mean posted 1.817x; $0.990 per $1 |
| Same legs regrouped by game (SAMEGAME) | 213 tickets; wins 132 against 121.7; +4.8 pp (SE 3.1); $1.030 per $1 |
| INDEP by block | Dec 3–10: 44 of 88 (45.0 expected); Dec 11–17: 37 of 59 (33.3); Dec 18–25: 30 of 53 (30.3); Dec 26: 8 of 14 (7.2) |
| INDEP by cap rank | rank 0: p 0.953, hit 0.960, 12 wins of 17 (11.9); ranks 1–2: 0.942 / 0.933; ranks 3–5: 0.925 / 0.929; rank 6+: 0.896 / 0.906 |
| Tighter rung of the top player | Kalshi pool 54 legs, p 0.872, hit 0.907; NCAAB pool 277 legs, p 0.894, hit 0.866 |
| Variants (wins against expected at mids) | 4 legs 161 / 156.0 of 214; 12 legs 98 / 94.1; with PAD legs, 8 legs 137 / 132.5 of 220, posted 1.629x, $0.965 per $1 |
| Fixed 2.0x target | ADMIT safest-first 65 / 63.5 of 145 (9.7 legs); with PAD 57 / 55.6 of 130 (10.8 legs); lowest ask first 85 / 72.6 of 163 (5.6 legs) |
| Fixed 1.5x target | ADMIT 123 / 120.7 of 199 (6.1 legs); with PAD 110 / 111.0 of 188 (7.7 legs) |
| Walk-forward calibration, Dec 11–26, Kalshi sports | 3,377 legs, 11 dates; hit 0.900 against mid 0.893 (+0.7 pp, SE 0.5); Brier ask 0.0883, mid 0.0884, mid + class offset 0.0884 |
| Same, NCAAB | 2,803 legs; hit 0.896 against 0.897; Brier 0.0920 / 0.0919 / 0.0923 |
| Add-on tiers (17 bases) | new game 1,396 legs, hit 0.896 against 0.890 (+0.6, SE 0.8); same game other player 3,237, 0.895 against 0.894 (+0.1, SE 0.5); same player other stat 189, 0.915 against 0.898 (+1.7, SE 2.4) |
| Add-on tiers given the base ticket hit | new game 733 legs +1.0 (SE 1.0); same game other player 2,103 legs −0.2 (SE 0.7); same player other stat 117 legs +5.2 (SE 1.7) |
| Re-quote guard, time-interpolated base (30 additions) | clean new game 11 KEEP / 1 RECHECK / 1 DROP_ADD of 13 (mean credit 0.999); new game with a 99¢+ leg 2 / 1 / 2 of 5 (0.987); same game 0 / 2 / 10 of 12 (0.928) |
| Re-quote guard, same-read control | clean new game 12 / 0 / 1 of 13; new game with a 99¢+ leg 1 / 1 / 3 of 5; same game 0 / 1 / 11 of 12 |
| Real tickets, fully priced | 413 tickets, $744.74 staked, 406 lost, 2,189 missed ticket-legs; 200 lost only on legs the rule does not admit |
| Admitted core of real tickets (2+ ADMIT legs) | 275 tickets; 71 cores fully hit against 69.5 expected from asks |
| Audit verdicts on real tickets | BLOCK 253, ADVISE 143, PASS 17; zones SHORT 64, MID 77, LONG 160, XL 112 |
| Ticket-legs by ledger status (ask, hit) | ADMIT 6,524 (0.904, 0.902); BELOW_BAND 3,203 (0.774, 0.754); BLOCK_UNPROT 3,028 (0.834, 0.829); PROT_FLOOR_SOFT 1,562 (0.906, 0.844); PAD_NOBID 270 (0.985, 1.000); ABOVE_BAND 11 (1.000, 1.000) |
| Protected YES floors, unique legs, Dec 21–23 then Dec 24–26 | 96¢+: 42 of 42, 49 of 49; 90–95¢: 155 of 184, 91 of 104; 85–89¢: 107 of 128, 63 of 76; under 85¢: 92 of 130, 48 of 65 |
| Dabble slips | 78 slips, all exactly 16 legs, 1 with a repeated player; 54 fully graded, mean 10.48 hits against 10.17 predicted; 14 at 13+ hits, none perfect |
| Dec 27 shadow legs | 1,295 rows: ADMIT 359 (NBA NO ceilings 319, NHL NO ceilings 40), BELOW_BAND 423, BLOCK 445, PAD 60, WIDE 8; 19 games, 162 units; no quote at or after tip |
| Dec 27 shadow tickets (forward test, ungraded) | 11 tickets, 84 legs; expected leg hits 76.9; expected tickets with every leg hit 5.69 at mids (6.03 at asks); $55.00 of example stakes |
| Test fixture, stage 2 | three 6-leg tickets: posted 1.5138x / 2.0621x / 2.2826x; survival at mids 0.6259 / 0.4529 / 0.4134; payout on $5.00 $7.36 / $9.90 / $10.93 |

## Python functions

```
parse_ticker(tk, side) -> dict
leg_features(quote) -> dict                                   # cla268.practical_rule.leg.v1
addon_tier(candidate, base_legs) -> str
sequence_tickets(legs, n_max=8, n_min=4, stake_usd=5.0, base_legs=None, exposure=None,
                 unit_cap=1, allow_same_game=False, include_pad=False) -> list   # ...ticket.v1
requote_guard(added, mult_before, mult_after, prev_best_maker_present, same_game=None,
              posted_before=None, posted_after=None) -> dict                    # ...requote.v1
audit_ticket(legs, book="kalshi", stake_usd=None, protected_picks=None,
             ticket_id=None, slate=None) -> dict                               # ...audit.v1
```

Notes on behaviour that the jq stages do not have (so only the hand-worked unit tests cover it, not a jq fixture):

- `sequence_tickets` with `base_legs`: games on the base are skipped unless `allow_same_game`; base units count toward `exposure`; a unit at `unit_cap` is skipped and the next player in that game is offered, never a tighter rung; a candidate on the same unit and stat as a base leg is never offered; `n_max` and `n_min` count added legs, while products, counts and flags cover base plus added legs. `include_pad=True` adds `PAD` legs to the pool.
- `requote_guard` with `posted_before` and `posted_after`: credit is the change in quote ÷ posted product read at the same moment (`control: "same_read"`); otherwise `control: "time_interpolated"`.
- `audit_ticket` with bids present uses the stage-1 statuses (`WIDE`, `PAD`); `protected_picks=False` blocks; `book="dabble"` blocks unless the slip has exactly 16 legs and only core-sport legs, and flags a repeated player.
- Each sequencer round offers one unit per game; an offer cut by `n_max` is not carried to a later round. This matches the jq stage and is a simplification, not a design choice to keep.

## Traps

- Tracker quotes cover standard series only, so every YES floor in the panel is `BLOCK` (`yes_prop_without_prot`). Protected floors reach a ticket through the routing in `CLA-261_scripts`, and are then subject to the 96¢ floor here.
- Dec 26 rows with source `d26_res` come from the 5:00 PM PT universe snapshot, which includes games already in play; every replay drops them.
- Four of the 34 GB-145 additions hold a soccer leg and are excluded from the guard replay (scope rule).
- The ledger stores no bid, so the audit of real tickets uses the ask-only statuses; `PAD_NOBID` is a fallback, not the cost-ratio test.
- The fixture holds no ladder with two admitted rungs; the safest-rung rule is covered by the hand-worked unit test only.
- jq `round` rounds halves away from zero; the port uses `jq_round`, not Python `round()`.
