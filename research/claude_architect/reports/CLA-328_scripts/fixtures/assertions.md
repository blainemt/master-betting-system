# CLA-328 tagger fixtures: assertions and defects

Run on 2026-12-27 about 4:15 PM PT with inline jq (the body of `../stage_tagger.jq` pasted between single quotes). Python never ran.

```
cat fixtures/shadow_fixture.jsonl fixtures/tickets_fixture.json | jq -c -n '<stage_tagger.jq body>' > fixtures/expected_tagger_output.jsonl
cat fixtures/edge_shadow.jsonl fixtures/edge_tickets.json | jq -c -n '<stage_tagger.jq body>' > fixtures/edge_output.jsonl 2> fixtures/edge_stderr.txt
```

Files: `shadow_fixture.jsonl` (8 synthetic shadow rows), `tickets_fixture.json` (5 synthetic receipts, one JSON object per line), `expected_tagger_output.jsonl` (25 rows: 20 leg rows, 5 ticket rows), `edge_shadow.jsonl` (1 row), `edge_tickets.json` (3 receipts), `edge_output.jsonl` (3 rows, then the run stops), `edge_stderr.txt` (the jq error).

All players, tickers, prices and receipts are invented. Nothing here is a real leg or a real result.

## Result

**22 PASS, 7 FAIL of 29.** Every FAIL is a tagger behaviour that differs from what the rule name promises; each maps to a defect below. `stage_tagger.jq` was not changed.

## Assertions

| # | Fixture | Expectation | Observed | Result |
|---|---|---|---|---|
| A01 | FX_STACKS | Brunson PTS + AST is a two-stat stack; Randle is stacked too: `stack_players` = 2 | 2 | PASS |
| A02 | FX_STACKS | Randle REB 4+ and REB 6+ is a nested same-stat pair: `nested_same_stat_players` = 1 | 1 | PASS |
| A03 | FX_STACKS | Randle has three legs: `stack3_players` = 1, `max_legs_one_player` = 3 | 1, 3 | PASS |
| A04 | FX_STACKS | Assists YES on a non-driver (Randle AST 2+) carries `L4_H1_WATCH_AST_NONDRIVER`; `h1_watch` = 1 | rule present; 1 | PASS |
| A05 | FX_STACKS | Assists YES on a driver (Brunson AST 4+) carries no L4 | rules `[]` | PASS |
| A06 | FX_STACKS | Quote 0.99 / 0.91 carries `L6_WIDE_QUOTE:AUDIT`; `wide_quote_legs` = 1 | rule present; 1 | PASS |
| A07 | FX_STACKS | `exp_miss_mid` = 0.08 + 0.09 + 0.05 + 0.13 + 0.05 = 0.40; `prod_mid` = 0.65735 | 0.4; 0.65735 | PASS |
| A08 | FX_SIDES | Moneyline YES on NYK with a BKN floor (Randle) in the same game counts as opposed | counted | PASS |
| A09 | FX_SIDES | Spread YES on HOU with a HOU floor (Smith) is not opposed; the LAC floor (Strus) is: `opposed_side_floors` = 2 | 2 | PASS |
| A10 | FX_SIDES | Token `LACMSTRUSSF` resolves to prefix `LACMSTRUS`: `pid` f001, `tm` LAC | f001, LAC | PASS |
| A11 | FX_BLOCKS | Player NO on a FOULDRAW_HI player carries `L2_PLAYER_NO_CEILING:BLOCK_STANDING` and `S1_WATCH`; `player_no_legs` = 1 | both present; 1 | PASS |
| A12 | FX_BLOCKS | Non-Protected YES player leg carries `L1_PROT_REQUIRED:BLOCK_STANDING`; `yes_nonprot_player` = 1 | present; 1 | PASS |
| A13 | FX_BLOCKS | Token `HOUJSMITHJR5` resolves to `HOUJSMITHJR` (f008), not `HOUJSMITH` (f007) | f008 | PASS |
| A14 | FX_BLOCKS | Unresolvable token `LACZZUNKNOWN9`: `pid` null, `L3_UNRESOLVED`; `resolved` = 6 of 7 | null, present; 6 | PASS |
| A15 | FX_BLOCKS | THIN_SAMPLE player: `L3_FLAGS_SUPPRESSED`, `fl` empty although the shadow row lists DRIVER_HI; `driver_hi_legs` = 1 (Gilgeous only) | present, `[]`; 1 | PASS |
| A16 | FX_BLOCKS | NO_HISTORY player with an assists YES leg: `L3_FLAGS_SUPPRESSED` and no L4; `h1_watch` = 0 | present, no L4; 0 | PASS |
| A17 | FX_BLOCKS | LISTED_OUT player (status OK_STALE) carries `L5_LISTED_OUT:AUDIT`; `listed_out` = 1 | present; 1 | PASS |
| A18 | FX_BLOCKS | NFL leg yields no leg row and no NBA rule; `n_legs` = 10, `n_nba_player` = 7 | no row; 10, 7 | PASS |
| A19 | FX_BLOCKS | Leg with a null bid: `mid` = ask = 0.97, no L6, counted in `exp_miss_mid` (0.98) and `usable` = 4 | 0.97, no L6; 0.98; 4 | PASS (as coded; see D7) |
| A20 | FX_BLOCKS | A spread NO leg alone creates no opposed flag: `opposed_side_floors` = 0 | 0 | PASS (as coded; see D5) |
| A21 | FX_BLOCKS | A NO ceiling (PTS 25) and a YES floor (PTS 10) on one player are a corridor, not a nested pair: `nested_same_stat_players` = 0 | 1 | **FAIL** (D6) |
| A22 | FX_EMPTY | No player resolves: `max_legs_one_player` = 0 | null | **FAIL** (D3) |
| A23 | FX_SIDE_NO | Moneyline NO on HOU is a LAC-side leg; the HOU floor should count as opposed: `opposed_side_floors` = 1 | 0 | **FAIL** (D5) |
| A24 | FX_SIDE_NO | Bare token `HOUJSMITHJR` on a leg whose `player` is "Fixture Smith" (f007): expect f007 or an ambiguity flag | f008, no flag | **FAIL** (D8) |
| A25 | FX_SIDE_NO | Strus PTS + AST stack: `stack_players` = 1, `max_legs_one_player` = 2; AST on a driver has no L4 | 1, 2; no L4 | PASS |
| A26 | EDGE_TWO_LETTER_TEAM | Spread YES on `SA7` with a floor on the same team (prefix `SAVWEMBANYAMA`): `opposed_side_floors` = 0 | 1 | **FAIL** (D1) |
| A27 | EDGE_NO_QUOTES | A ticket whose legs have no ask: a ticket row with null `exp_miss_mid`, and the next ticket still processed | jq error, exit 5; `EDGE_AFTER_ERROR` never emitted | **FAIL** (D2) |
| A28 | boundary probe | Quotes exactly 5c wide are flagged by L6 | 0.95/0.90, 0.96/0.91 and 0.97/0.92 not flagged; 0.99/0.94, 0.93/0.88, 0.92/0.87 and 0.90/0.85 flagged | **FAIL** (D4) |
| A29 | all rows | Every row is inert: `promoted` false, `action` "NONE", schema `cla328.nba06.legrules.v1` | 25 of 25 | PASS |

## Defects

Each defect is in `stage_tagger.jq` as saved. None was fixed here.

- **D1. Team codes are cut at three characters.** `tm` is `$pf[0:3]` for players and `.[0:3]` of the last ticker segment for side legs. With a two-letter team code the side leg gives `SA7` and the player gives `SAV`, so a same-team floor is counted as opposed (EDGE_TWO_LETTER_TEAM, leg `SAVWEMBANYAMA1-8`). No two-letter code appeared in the December 27 receipts; this is a latent fault. Fix: take the side team as the leading letters of the last segment (`capture("^(?<t>[A-Z]+)")`) and test `$pf | startswith($team)` instead of comparing slices.
- **D2. A ticket with no quoted leg stops the whole run.** `add` over an empty list is null and `null * 100` raises "null (null) and number (100) cannot be multiplied" (EDGE_NO_QUOTES); every later ticket is lost (EDGE_AFTER_ERROR). `prod_mid` has the same fault (`null | exp`). Fix: `(... | add // 0)` for the miss sum, and emit `prod_mid` as null when no leg has a mid.
- **D3. `max_legs_one_player` is null when no player resolves** (FX_EMPTY). Fix: `($G | map(length) | max // 0)`.
- **D4. The 5c width test fails on some exact 5c quotes.** `(.ask - .bid) >= 0.05` is a float comparison: 0.95 − 0.90 evaluates to 0.04999999999999993. Three of seven exact-5c pairs probed were not flagged. Fix: `(((.ask - .bid) * 1000) | round) >= 50`.
- **D5. Side legs on the NO side are ignored.** `$sides` keeps only `side == "yes"` moneyline and spread legs. A moneyline NO on HOU is a bet on LAC, yet the HOU floor in the same ticket is not counted (FX_SIDE_NO, leg `HOUJSMITHJR-4`). A spread NO ("NO LAC wins by over 9.5") is ignored too; that one is defensible, because it leans against a blowout and not toward a winner. Fix: treat a moneyline NO on team A as a YES on A's opponent (the other three letters of the game key); leave spread NO legs out and say so in the rule text.
- **D6. `nested_same_stat_players` ignores the side.** It counts any player with two legs on one stat. A NO ceiling and a YES floor on the same stat is counted (FX_BLOCKS, Smith PTS NO 25 and PTS YES 10). Fix: group by stat and side before comparing counts.
- **D7. A null bid makes `mid` equal the ask.** The leg's miss probability is then understated in `exp_miss_mid` (FX_BLOCKS, leg `HOUJSMITH10-10`: 0.03 counted from a 0.97 ask), and L6 can never fire on it. Fix: carry `mid: null` plus a `NO_BID` rule, or use the ask and add the leg to a separate `no_bid_legs` count.
- **D8. Token resolution never checks the receipt's player name.** A bare token `HOUJSMITHJR` matches both `HOUJSMITH` + suffix `JR` and `HOUJSMITHJR` + no suffix; the longest prefix wins silently (FX_SIDE_NO: receipt says "Fixture Smith", tagger returns f008). Fix: when two or more prefixes pass the remainder test, emit `L3_AMBIGUOUS` and prefer the candidate whose `nm` matches the leg's `player`.
- **D9. `L5_LISTED_OUT` is suppressed for thin or new players (by reading the code; no fixture leg).** `fl` is emptied when status is not OK or OK_STALE, and L5 reads `fl`. A player listed Out with THIN_SAMPLE or NO_HISTORY status gets no audit flag. Fix: test LISTED_OUT on the raw shadow flags, before the suppression.
- **D10. Ticket counts and leg rows cover different sets.** `wide_quote_legs`, `exp_miss_mid` and `prod_mid` run over every leg of the ticket, including other sports and team legs, while leg rows are emitted only for NBA player legs. A reader cannot rebuild those three ticket fields from the leg rows. Fix: emit a slim row for every leg, or name the fields `..._all_legs`.
- **Cosmetic.** `mid` is not rounded (0.9299999999999999 on FX_SIDES, leg `HOUJSMITH10-6`). The flag counts (`driver_hi_legs`, `paint_hi_legs`) count legs, not players: FX_STACKS shows `paint_hi_legs` = 5 for two players.

Checked and found sound: `usable` is a boolean false (never null) for legs with no player; a non-NBA leg with a player name is not treated as an NBA player leg; a prefix that is the start of a longer prefix resolves correctly when the token carries digits (`HOUJSMITH10` to f007, `HOUJSMITHJR5` to f008).
