# CLA-434 scripts: penalty and power-play value, failure-mode and post-mortem review (catalog NHL-07)

Report: `research/claude_architect/reports/cla-434_failure_mode_and_post_mortem_review_penalty_and_power_play_v.md`.
Built 2026-12-27, 22:09 to about 22:40 PT, by Claude Architect worker 6. Research only.

- No SQLite database, parquet file or network source was opened. Every input is a JSON/JSONL extract already in `research/`.
- No production file was edited. No order, RFQ or daemon was touched.
- Outcomes are used through 2026-12-26 only. Nothing from Dec 27 onward was graded.
- `python3` (every form) was refused in this session, so `cla434_pm.py` is **unexecuted**. Every number in the report comes from the inline jq passes below.

Paths: `R` = `research/claude_architect/reports`, `OUT` = `R/CLA-434_scripts`. Type the paths out in full; the research runner refuses shell variables.

## Inputs (read-only)

| File | Use |
|---|---|
| `R/CLA-269_scripts/audit_legs_replay.jsonl` | Placed Kalshi ticket-legs for all sports (ticker, side, ask `a`, result `y`, ticket id, stake, contracts, tag). Its 2,018 NHL rows cover 147 tickets, Dec 3–26 |
| `research/loss_autopsy/legs_all.jsonl` | `placed_in_game` and `lead_h` per (tag, ticker, side), used for timing (Dec 1–22 only) |
| `R/CLA-245_scripts/stage_a_games.jsonl`, `stage_a_dec26.jsonl` | 611 games with per-skater goals, assists, PP goals, PP assists, team PP goals and penalties (Sep 29 – Dec 26) |
| `R/CLA-245_scripts/stage_b_asof.jsonl` | Strictly prior-date skater features (`p_ppp1` = P(1+ PP point), `pppr`, `ppshare`) and game features (`xppg`, `xpen`) |
| `R/CLA-340_scripts/legs340.jsonl` | 2,427 graded tracker `KXNHLPTS` legs (placed and passed), with as-of `f.p_ppp1` |
| `R/CLA-340_scripts/elig340.jsonl` | 14,215 eligible skater-games, used for the star-floor pair pass |

## Files written

| File | Rows | Content |
|---|---:|---|
| `rg434.jsonl` | 22,606 | 611 game rows (`kind:"G"`) plus 21,995 skater-game rows (`kind:"P"`) with name keys `k1` and `k2` |
| `legs434_raw.jsonl` | 2,018 | Placed NHL ticket-legs joined to game, player, realised stat `act`, PP part `actpp`, as-of `pp1` |
| `legs434.jsonl` | 2,018 | Plus ticket outcome, `v`/`v0` (value with and without PP goals), `ppdrv`, `ppx` (`pp1` ≥ 0.20), `uq` |
| `legs434t.jsonl` | 2,018 | Plus timing `pre`/`ig`/`lh` from `legs_all.jsonl` |
| `tk434.jsonl` | 147 | NHL-bearing tickets: all-sport leg count, misses, stake, contracts, won |
| `slate_rank_xppg.jsonl` | 164 | December games with expected PP goals ranked within the slate (`terc` lo/mid/hi) |
| `res_P1_unique_no_legs_by_pp1.json` | | Report 4.2 |
| `res_P2_universe_no_legs.json`, `res_P2b_rung2_hi_pp_stability.json` | | Report 4.3 |
| `res_P3_ticket_counterfactuals.jsonl`, `res_P3b_v1_placebo.json` | | Report 5 |
| `res_P4_ticket_pair_comiss.json` | | Report 4.5 |
| `res_P6_ppdrv_leg_reuse.json`, `res_P6b_ppdrv_by_game.jsonl` | | Report 4.6 |
| `res_P7_star_floor_unit_pairs.json` | | Report 4.7 |
| `res_P8_walkforward_pp_offset.json` | | Report 4.4 |
| `res_P9_reuse_cap.jsonl` | | Report 5 |
| `res_P10_timing.json` | | Report 4.8 |
| `stage_pm434.jq` | | Shadow post-mortem stage (executed inline; the file is the executed one-line body) |
| `shadow_cla434_pm.jsonl` | 2,165 | Stage output on the full data: 2,018 leg rows plus 147 ticket rows |
| `tests/fixture_tickets_legs.jsonl`, `tests/expected_pm.jsonl` | 49, 49 | Three real tickets (QRa Dec 3, K10b Dec 11, U15 Dec 15) and the recorded stage output |
| `cla434_pm.py` | | Unexecuted Python port of the stage, plus the replacement-at-ask counterfactual; `--selftest` diffs against `tests/expected_pm.jsonl` |

## Run order (every step ran inline as shown)

1. **B1 realised table.** Run `cat R/CLA-245_scripts/stage_a_games.jsonl R/CLA-245_scripts/stage_a_dec26.jsonl | jq -c '<B1>' > OUT/rg434.jsonl`. B1 does three things:
   - It folds accents (`gsub` over common Latin diacritics, then `ascii_upcase`).
   - It emits one `G` row per game: `tot`, PP goals, penalties.
   - It emits one `P` row per skater with `pts = g + a` and `ppp = ppg + ppas`. Name keys: `k1` = first initial + all later name tokens, letters only; `k2` = first initial + last token.
2. **B2 leg join.** Run `grep '"sport":"nhl"' R/CLA-269_scripts/audit_legs_replay.jsonl | cat OUT/rg434.jsonl R/CLA-245_scripts/stage_b_asof.jsonl - | jq -c -n '<B2>' > OUT/legs434_raw.jsonl`.
   - Kalshi to NHL team codes: LA→LAK, SJ→SJS, TB→TBL, NJ→NJD.
   - Game key: date token plus away+home Kalshi codes.
   - Player token: digits stripped, then the team prefix stripped; the rest is looked up as `k1`, then `k2`.
   - Stat by series: PTS → (pts, ppp), GOAL → (g, ppg), AST → (a, ppas).
   - Match rate: 1,725 of 1,734 player legs. The 9 unmatched are Brandsegg-Nygård and Lekkerimäki, 3 unique tickers.
3. **B3 annotate.** Run `cat OUT/tk434.jsonl OUT/legs434_raw.jsonl | jq -c -n '<B3>' > OUT/legs434.jsonl`.
   - A NO leg that missed is `ppdrv` if the value without PP goals, `v0`, is under the threshold.
   - `v0` by leg type: player legs use `act − actpp`; TOTAL uses `tot − game PP goals`; SPREAD uses the margin after removing both teams' PP goals; TEAMTOTAL uses the team's goals minus its PP goals.
   - Grading check (all agree): player NO wins iff `act < th`, and YES iff `act ≥ th`, for 1,725 of 1,725. TOTAL and SPREAD YES win iff value ≥ the ticker number.
4. **B4 timing.** Run `grep '"sport": "nhl"' research/loss_autopsy/legs_all.jsonl | jq -c '{lk:(.tag+"|"+.ticker+"|"+.side), ig:(.placed_in_game // false), lh:.lead_h}' | cat - OUT/legs434.jsonl | jq -c -n '<B4>' > OUT/legs434t.jsonl`.
   - `pre = (not ig) and (lead_h null or > 0)`, the CLA-430 definition.
   - Dec 26 has no timing source, so its `pre` is null.
5. **B5 tickets.** Run `jq -s -c 'group_by(.ticket) | map({...won: no miss and no ungraded leg...}) | map(select(.nhl > 0))[]' R/CLA-269_scripts/audit_legs_replay.jsonl > OUT/tk434.jsonl`.
6. **B6 slate rank.** Take the `kind:"g"` rows of `stage_b_asof.jsonl` with `d ≥ 2026-12-03`. Sort each date by `xppg`; the bottom `floor(n/3)` are `lo`, the top `floor(n/3)` are `hi`, the rest `mid`. Slates of under 3 games are all `mid`.
7. **Analysis passes P1–P10.** Each is a `jq -s -c` over `legs434t.jsonl` (plus `tk434.jsonl` / `slate_rank_xppg.jsonl` where needed), written to the `res_*` files.
8. **Stage.** Run `cat OUT/slate_rank_xppg.jsonl OUT/tk434.jsonl OUT/legs434t.jsonl | jq -c -n '<stage_pm434.jq>' > OUT/shadow_cla434_pm.jsonl`. For the fixture, swap the two middle files for `tests/fixture_tickets_legs.jsonl`.

The full bodies of B2, B3, P1, P3, P3b, P8 and the stage are reproduced in the report appendix.

## Shared definitions

- **Game-clustered gap:** `gap = Σ(y − a)/N` and `se = sqrt(Σ_g (Σ_{i∈g}(y_i − a_i) − gap·n_g)²)/N`.
- **Unique leg:** `uq = ticker|side`. It takes the mean ask over copies and the first copy's other fields.
- **Replacement-at-ask counterfactual:** a vetoed leg is replaced by one that hits with probability equal to its ask (0.90 when the ask is null). A ticket's probability is 0 if any kept leg missed, otherwise the product of the replacement probabilities. The ticket payout is held at `contracts`. When contracts are null (3 Dec 26 tickets), the payout falls back to stake × the multiplier in the tag.
- **Placebo for V1:** 200 deterministic draws. Each unique NO player leg gets `u = ((h · (s·7919 + 13)) mod 10007)/10007`, where `h` = Σ (position+1) × codepoint of `uq`. A draw vetoes legs with `u` under the PP-exposed share of the leg's ask band (<80c, 80–90c, ≥90c, null).

## Traps met

- jq object shorthand `{d, w, ask, p}` takes the field `.p`, not the variable `$p`. `legs340.jsonl` has a field `p` (the player id), so the first P8 run printed Brier values near 7e13. Write `q:$pp`.
- A jq `reduce` stage that errors on one row stops all later output rows (an unmatched player had a null `act`). Guard null stats before arithmetic and check `wc -l` against the input.
- 180 of the 2,018 NHL ticket-legs have no recorded ask. All 16 NHL legs of the winning Dec 15 ticket are among them.
- `legs_all.jsonl` timing covers only Dec 1–22, and only 1,776 of the 1,916 audit legs on those dates. Dec 26 is all unknown.
- The Dec 27 prewarm pool lists NHL series GAME, SPREAD, TEAMTOTAL and TOTAL only. No NHL `*PROT` series exists, so no NHL protected star floor can be built.
