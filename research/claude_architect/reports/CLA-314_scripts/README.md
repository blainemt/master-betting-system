# CLA-314 scripts: leg-selection rules from catchable target rate (NFL-03)

Written 2026-12-27 (PT). Research only. Report: `../cla-314_leg_selection_rules_catchable_target_rate.md`.

## What ran and what did not

- **Ran here:** the `jq` programs P1–P18 below, each as one inline single-quoted program from the repository root. Every number in the report comes from them. Three defect checks (D-runs, at the end) also ran.
- **Did not run here:** `leg_rules_nfl03.py` and `test_leg_rules_nfl03.py`. The runner refused every `python3` form in this session. The Python restates stages S1–S3 and its tests assert the `jq` outputs on disk. Run the tests before using it:

```
python3 -m pytest -q research/claude_architect/reports/CLA-314_scripts/test_leg_rules_nfl03.py
python3 research/claude_architect/reports/CLA-314_scripts/test_leg_rules_nfl03.py     # same tests, no pytest
```

- **Did not run here:** the three `.jq` stage files as files. `jq -f` is refused in this runner, so each body was run by pasting it inline. The files hold the bodies exactly as run, under a comment header.
- **Holdout:** no result for a game on or after 2026-12-27 was opened. The Dec 27 pool rows are pre-game quotes taken at 8:05 AM PT; every shadow row has `result: null`.

## Files

| File | Rows | What it is | Built by |
|---|---:|---|---|
| `legs.jsonl` | 30,564 | CLA-219 walk-forward legs (F90 floors, C90 ceilings, B4/B5 breakouts, 2023–2026) with game, team, opponent, name, `vol4`, team spread `fav`, actual stat `x` added | P1 |
| `pair_corr.jsonl` | 21 | Residual correlation, both-hit and both-miss rates by leg-class pair and relationship (`SP` same player, `SQ` teammates, `OG` opposing teams, `XG` other game same week) | P2 |
| `floor_cells.json` | 1 | F90 floor cells (band, position, quarterback change, catch heat, profile, volume, spread, season) and the rule ladder R0–R6 | P3 |
| `block_replay.jsonl` | 3 | Blocks of 2, 3, 4 floors rated 0.93+ built under different caps: all-hit rate against the product of ratings | P4 |
| `pool_0805_join.jsonl` | 99 | NFL receiving legs of the 8:05 AM PT Dec 27 pre-game pool joined by player name to the CLA-219 week-16 shadow rows | P5 |
| `real_ticket_audit.json` | 1 | First pass over the 229 placed NFL receiving ticket-legs (34 tickets): side, PROT split, same-team and same-player stacks per ticket | P6 |
| `rung_offset_cells.json` | 1 | Hit rate at the chosen rung, one or two rungs safer and one rung tighter; all-rung calibration bands for floors and ceilings | P7 |
| `ordering_tests.json` | 1 (11 tests) | Per-week selection order A against order B, week-clustered difference | P8 |
| `real_ticket_audit2.json` | 1 | Unique placed legs by side and series, same-player groups, YES legs per team-game, per-ticket caps | P9 |
| `volume_lookup.json` | 1 (42 cells) | Hit rate by market, rung index 0–2 and `vol4` band (2023–2026), plus a walk-forward check of the lookup against the model rating | P10 |
| `team_multimiss.json` | 1 | Team-games with two or more floor players: observed misses against the independent expectation, split by quarterback flags | P11 |
| `floor_vs_game_events.jsonl` | 7 | Floor hit rate against same-game tail totals, winners and a 10-point cushion | P12 |
| `rule_replay.json` | 1 | Walk-forward volume tiers (ANCHOR, SUPPORT) on deepest-rung floors: hit rate, calibration, Brier by tier, season, market, model-rating band | P13 |
| `shadow_legrules_dec27_0805.jsonl` | 99 | Stage S1 output, schema `cla314.nfl03.legrules.v1` | P14 |
| `ticket_lint.json` | 1 | Stage S3 output: lint flags per placed ticket, counts, the Dec 21 Chiefs block | P15 |
| `wf_floor_tiers.jsonl` | 2,644 | Deepest-rung floors with a walk-forward tier (q ≥ 0.915), model rating `p2`, outcome | P16a |
| `assembly_replay.json` | 1 | Stage S2 output: four-ticket wave per week with caps and without, 70 weeks, plus week 202615 | P16b |
| `real_yes_volume_rule.json` | 1 | The volume rule applied to the 47 joined placed YES receiving legs | P17 |
| `s1_leg_rules.jq`, `s2_assemble.jq`, `s3_ticket_lint.jq` | | Stage bodies as run (P14, P16b, P15). Not executed as files. | hand |
| `leg_rules_nfl03.py` | | Standard-library port of S1–S3 with a CLI (`legs`, `assemble`, `lint`). `PROMOTED = False`. **Not executed.** | hand |
| `test_leg_rules_nfl03.py` | 39 tests | `unittest` cases; golden values are the `jq` outputs above. **Not executed.** | hand |
| `shadow_legrules_dec27_0805_fixed.jsonl` | 99 | S1 re-run with the false-as-null and margin-rounding fixes (D1). Decisions identical; 54 `notes` differ | D1 |
| `assembly_replay_fixed.json` | 1 | S2 re-run with tier-first candidate choice and an explicit tie-break (D2). Every aggregate identical to 4 decimals | D2 |

## Golden values (2026-12-27 run)

- P1: 30,564 legs, 0 without a game key; F90 3,293, C90 13,880, B4 8,284, B5 5,107; 70 weeks, 1,044 games.
- P2: same-player floors r 0.6598 (se 0.0761), both miss 5.15% against 0.58% expected, 1,339 pairs. Teammate floors r 0.0317 (se 0.0449), 1,579 pairs. Opposing teams r 0.0054. Other game, same week r −0.0034 (se 0.0044). Same-player floor + ceiling: both miss 0 of 4,632.
- P3: all floors 3,293, rated 0.9226, hit 0.9229, Brier 0.0714. Quarterback change 314 legs, hit 0.8885. Highest-rung floors rated 0.96+: 106 legs, hit 0.8774.
- P4: pairs of same-team floors 154, all hit 0.9091 against 0.8991; top-rated week pairs 413, all hit 0.8523 against 0.898.
- P5: 99 legs, 91 joined; unjoined are five running backs.
- P7: floor at the chosen rung 0.9229 (3,293); one rung safer 0.9681 (1,127); one rung tighter 0.84 (3,293). All-rung floors rated 0.96–0.98: 1,052 legs, hit 0.9629. Ceilings rated 0.98+: 12,710 legs, hit 0.9893.
- P8: ceilings 0.90–0.95, top 16 per week: rating order 0.9366, unflagged first 0.9571, t 3.18. Top 8: t 1.19. Floors top 6 with the quarterback veto: −0.0072, t −1.0.
- P9: unique placed legs: NO 86 (31 player-games, 80 hits); YES non-PROT 21 (19 hits); YES PROT 30 (22 hits). Chiefs, Dec 21: 12 YES legs on 4 players, 8 misses.
- P10: 2+ receptions by `vol4`: 0.6118, 0.7254, 0.8106, 0.8717, 0.8969, 0.9222, 0.955. 15+ yards: 0.6081, 0.71, 0.7972, 0.8531, 0.8943, 0.9189, 0.9455. Walk-forward, lookup 0.93–0.96: 1,018 legs, hit 0.944.
- P11: 486 team-games with two or more floor players; two or more players missed in 5 against 2.81 expected; 4 of the 5 had `okqb` 0 (45 team-games, 0.22 expected).
- P12: floor hit 0.9129 when the game stayed under close + 10 and 0.955 when it did not; joint 0.6972 against product 0.7048.
- P13: ANCHOR 876 legs, q 0.9496, hit 0.9361 (2026: 184 legs, 0.8967). SUPPORT 1,768, hit 0.927. Eligible with `p2` ≥ 0.96: 909 legs, hit 0.9637; `p2` < 0.93: 1,181, hit 0.9009.
- P14: 99 rows: PASS_THROUGH 8, REVIEW 1, VETO 90. Veto codes: VOLUME_BELOW_RUNG 90, OUT_OF_SCOPE 8, LOW_VOLUME 2. The one survivor: Jakobi Meyers 2+ receptions, ask 0.93, bid 0.87, `vol4` 10, `q_vol` 0.955, margin 0.025, `p_book` 0.9, ANCHOR, REVIEW (WIDE_QUOTE).
- P15: 34 tickets, 3 won, P&L $435.27. Flags: E1 21, E2 15, V1 10, V2 24, clean 5. Chiefs block: 11 tickets, P&L −$17.18, none lost on those legs alone.
- P16: 2,644 tier rows, 1,322 player-weeks. Caps: 1000x 68 legs hit 0.9853; 500x 65, 0.9538; 250x 113 legs, 0.9469, block 0.9016; 100x 139 legs, 0.9712, block 0.9429; 385 legs on 385 players; weeks by tickets hurt 0/1/2 = 58/10/2. No wave caps: 409 legs on 140 players; 0/2/4 = 66/3/1.
- P17: 47 joined YES legs, 20 player-games; 0 pass the volume rule; the 47 hit 39 (0.83) at a mean known ask of 0.815 and a mean lookup of 0.714.

## Defects found on review (2026-12-27)

None changes a number already printed. Each is either fixed in a `_fixed` copy or pinned by a unit test.

| # | Stage | Defect | Effect today | Status |
|---|---|---|---|---|
| 1 | S1 | `$l.sh.prof // null`: `//` treats `false` as missing, so `notes.profile_cold_catch` is `null` where the shadow feed says `false` | 54 of 91 in-scope rows carry `null` instead of `false`. No decision, tier or price field changes | Fixed in `shadow_legrules_dec27_0805_fixed.jsonl` (D1). The port follows either behaviour through `JQ_ALT_COMPAT` |
| 2 | S1 | `PASS_THROUGH` outranks every veto: a leg on a player with no shadow row passes through even on the NO side, off a PROT series or after kickoff | None: all 99 pool legs are YES, PROT, pre-game | Open. Test `test_out_of_scope_masks_other_vetoes` pins it. Suggested: standing-order vetoes first, then pass-through |
| 3 | S1 | `($q - $l.ask) < (0 - 0.01)` on raw floats: an exact one-cent gap such as 0.92 − 0.93 evaluates below −0.01 | None: the closest row is 0.0011 from the boundary | D1 compares `round((q − ask) × 10000) < −100`; same 99 decisions |
| 4 | S1 | Yard rungs 10, 20 and 30 are scored with the 15+, 25+ and 40+ lookup rows | 35 of 99 pool legs (23 at 10, 8 at 20, 4 at 30) carry an understated `q_vol`. Direction is conservative; the size cannot be measured because the panel has no 10, 20 or 30 rung. One veto could flip: Jakobi Meyers 20+ yards (ask 0.87, bid 0.80, `vol4` 10) is scored 0.9028 from the 25+ row, and the 15+ row is 0.9455, so the true 20+ rate may clear 0.915 (it would then be REVIEW on a 7-cent quote). Four 10+ yard legs at `vol4` 6 sit at 0.8531 and would need 6 points to flip | Open. State it next to any veto on those rungs |
| 5 | S1 | `LOW_VOLUME` also covers status `NO_HISTORY`; a `vol4` under 3 is read from the 3–4 band | 2 rows, both vetoed twice over | Cosmetic |
| 6 | S1 | `NOT_PREGAME` trusts the pool's `phase` label; there is no kickoff-minus-five-minutes check and `generated_at` is hard-coded | None: pool start times equal the shadow kickoffs on all 91 joined rows | Open |
| 7 | P5 | The pool-to-shadow join is by normalised player name only (no team check) | None seen | Open |
| 8 | S2 | Tie order is arbitrary. `p2` is rounded and heavily tied (1,238 tied values inside weeks; the two best anchors tie in 50 of 70 weeks), and ties fall in player-id order | An explicit tie-break (higher `vol4`, then id) changes the picks in 54 of 70 weeks and no aggregate to 4 decimals; week 202615 is unchanged | D2, `assembly_replay_fixed.json` |
| 9 | S2 | `max_by(.p2)` chooses a player's market by rating alone. In 2023, 266 player-weeks have an ANCHOR receptions row and a SUPPORT yards row; the SUPPORT row won in 90, which shut that player out of the three ANCHOR-only tickets | Candidate set differs in 18 weeks; no aggregate changes | D2 picks tier first |
| 10 | S2 | S2 reads tier rows with a model rating `p2`. S1 rows have no `p2`, so S1 output cannot feed S2 as written. Correction by the main thread (see `README_addendum.md`, P20–P21): the pool does carry a production `model_p` on 91 of the 99 legs; only the 8 running-back legs are `NO_MODEL_P` | The two stages were run on different inputs | Open: copy `model_p` into the S1 row as `model_rating` and gate S2 on it. That gate is validated on the research `p2`, not on `model_p` |
| 11 | S2 | The comparator named `no_caps` still takes one leg per player; it removes the wave caps only | Naming | Documented |
| 12 | S3 | `tmof` reads a two-letter team as three letters when the player's initial equals the next letter of the game string (a New England player with initial K in `NEKC` becomes `NEK`) | None: all ten team keys in the ledger parse correctly | Open. Test `test_latent_two_letter_team_fault_is_pinned` |
| 13 | S3 | `E1_same_player` fires on any two legs on one player, including a YES and a NO or two rungs; `V2_no_ceiling` fires on any NO receiving leg; the Dec 21 game key is hard-coded | As designed | Documented |

Checked and sound: `null < 0.30` is guarded by `$l.bid == null or`; the wide-quote test (`> 0.051`) reads 0.05 as not wide and 0.06 as wide in floats; no pool row has a null bid or ask; tier cuts 0.94 and 0.915 are at least 0.0012 from any lookup value; the per-ticket offense check and the wave offense cap work together as described (a third player from one offense is refused in every later ticket of the wave).

Port differences to keep in mind: `jq` `round` sends halves away from zero and Python `round` sends them to even (the port has `jq_round`); `max_by` keeps the last maximal element (the port uses `>=`); `group_by` and `sort_by` are stable and sort strings by code point; `add` of an empty list is `null`; `null` sorts below every number, so a null rung maps to index 0.

## Traps

- `python3` in every form and `jq -f` were refused. `jq -n` ran as a calculator (P18).
- The highest-rung cell rated 0.96+ (106 legs, hit 0.8774) is a selection effect of taking only the highest qualifying rung and rests on 2023. Use the all-rung bands in `rung_offset_cells.json` (0.96–0.98: 0.9629 of 1,052).
- `volume_lookup.json` `.table` pools 2023–2026 through Dec 25. It is as-of for the Dec 27 pool, but it contains the Dec 14–25 player-games that P17 scores, so P17 is in sample by about 20 of 7,000 rows. `rule_replay.json` and `wf_floor_tiers.jsonl` use prior seasons only.
- `legs_all.jsonl` repeats a leg once per ticket (229 rows, 137 unique) and its `result` counts cash-outs as wins. Count unique legs and player-games.
- A positive correlation between two YES legs raises the chance that both hit. The same-player pair hits together 0.8969 against 0.8529 expected. The cost of a stack is shared failure across tickets and the price a maker gives, not the ticket's hit rate.
- Picks can change with no change in any aggregate (defect 8). Compare pick lists, not only summaries.
- `okqb` is a post-game label (it includes in-game quarterback injuries). `qc` uses the games-file starter, which stands in for an announced starter.
- Two tickets in the ledger share a `tag`; group by `combo` (34 tickets).

## Programs

Paths are from the repository root and were typed in full; the runner refuses shell variables. Each program is one line with no apostrophes. Most build commands were followed by `&& jq -c 'to_entries[] | {k: .key, v: .value}' <output file>` (or `cat`) to print the result; those print passes are left out.

### P1. Leg join

```
mkdir -p /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts && cat /workspace/master-betting/research/claude_architect/reports/CLA-129_scripts/j3.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-219_scripts/wf_legs_v2.jsonl | jq -s -c '(reduce (.[] | select(.rg == null and .mk != null)) as $r ({}; .[$r.mk + "|" + $r.pid + "|" + ($r.s * 100 + $r.w | tostring)] = {g: $r.g, tm: $r.tm, opp: $r.opp, nm: $r.nm, vol4: $r.vol4, fav: $r.fav, x: $r.x})) as $L | .[] | select(.rg != null) | . + ($L[.mk + "|" + .pid + "|" + (.wk | tostring)] // {g: null})' > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/legs.jsonl
```

### P2. Pair correlation

```
jq -s -c 'def cls: if .rg == "F90" then "F" elif .rg == "C90" then "C" else "B" end; def r4: (. * 10000 | round / 10000); (map(select(.rg != "B4") | {g, wk, tm, pid, c: cls, p, y, e: (.y - .p), s: ((.p * (1 - .p)) | sqrt)})) as $A | ($A | group_by(.g) | map(. as $a | [range(0; length) as $i | range($i + 1; length) as $j | $a[$i] as $u | $a[$j] as $v | {t: (([$u.c, $v.c] | sort | join("")) + "_" + (if $u.pid == $v.pid then "SP" elif $u.tm == $v.tm then "SQ" else "OG" end)), g: $u.g, ee: ($u.e * $v.e), ss: ($u.s * $v.s), bh: ($u.y * $v.y), bm: ((1 - $u.y) * (1 - $v.y)), ms: ((2 - $u.y - $v.y) / 2), pp: ($u.p * $v.p), qq: ((1 - $u.p) * (1 - $v.p))}]) | add | group_by(.t) | map((map(.ee) | add) as $E | (map(.ss) | add) as $S | ($E / $S) as $r | (group_by(.g) | map((map(.ee) | add) - $r * (map(.ss) | add))) as $cl | ($cl | length) as $G | {t: .[0].t, pairs: length, games: $G, r: ($r | r4), se: ((($cl | map(. * .) | add) * $G / ($G - 1) | sqrt) / $S | r4), both_hit: ((map(.bh) | add) / length | r4), exp_both_hit: ((map(.pp) | add) / length | r4), both_miss: ((map(.bm) | add) / length | r4), exp_both_miss: ((map(.qq) | add) / length | r4), miss_rate: ((map(.ms) | add) / length | r4), miss_given_miss: ((map(.bm) | add) / (map(.ms) | add) | r4)})) as $W | (["F", "C", "B"] | map(. as $c | ($A | map(select(.c == $c)) | group_by(.wk) | map((map(.e) | add) as $E | (map(.s) | add) as $S | (group_by(.g) | map([(map(.e) | add), (map(.s) | add)])) as $gg | {num: (($E * $E - ($gg | map(.[0] * .[0]) | add)) / 2), den: (($S * $S - ($gg | map(.[1] * .[1]) | add)) / 2)}) | (map(.num) | add) as $N | (map(.den) | add) as $D | ($N / $D) as $r | (map(.num - $r * .den)) as $cl | {t: ($c + $c + "_XG"), weeks: length, r: ($r | r4), se: ((($cl | map(. * .) | add) * length / (length - 1) | sqrt) / $D | r4)}))) as $X | ($W + $X)[]' /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/legs.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/pair_corr.jsonl
```

Pair codes: the two leg classes sorted (`F` floor, `C` ceiling, `B` 100+ yard / 8+ reception breakout), then `SP` same player, `SQ` teammates, `OG` opposing teams, `XG` other games in the week. `r` = Σ e·e / Σ s·s with e = y − p and s = √(p(1 − p)); cluster = game (week for `XG`).

### P3. Floor cells and rule ladder

```
jq -s -c 'def r4: (. * 10000 | round / 10000); def cell: (length) as $n | if $n == 0 then null else ((map(.y) | add) / $n) as $h | ((map(.p) | add) / $n) as $p | (group_by(.wk) | map((map(.y - .p) | add) - length * ($h - $p))) as $cl | ($cl | length) as $C | {n: $n, C: $C, p: ($p | r4), hit: ($h | r4), gap: (($h - $p) | r4), se: (if $C > 1 then ((($cl | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n | r4) else null end), brier: ((map((.y - .p) * (.y - .p)) | add) / $n | r4)} end; def band: if .p < 0.93 then "a_0.90-0.93" elif .p < 0.96 then "b_0.93-0.96" else "c_0.96+" end; def volb: if .vol4 < 5 then "a_lt5" elif .vol4 < 7 then "b_5-7" else "c_7+" end; def favb: if .fav <= (0 - 7) then "a_dog7+" elif .fav < 0 then "b_dog" elif .fav < 7 then "c_fav" else "d_fav7+" end; def onepertm: group_by(.g + "|" + .tm) | map(max_by(.p)); (map(select(.rg == "F90"))) as $F | {overall: ($F | cell), by_mk: ($F | group_by(.mk) | map({k: .[0].mk, c: cell})), by_band: ($F | group_by(band) | map({k: (.[0] | band), c: cell})), by_k: ($F | group_by(.k) | map({k: .[0].k, c: cell})), by_qc: ($F | group_by(.qc) | map({k: .[0].qc, c: cell})), by_okqb: ($F | group_by(.okqb) | map({k: .[0].okqb, c: cell})), by_h3: ($F | group_by(.h3) | map({k: .[0].h3, c: cell})), by_prof: ($F | group_by(.prof) | map({k: .[0].prof, c: cell})), by_vol: ($F | group_by(volb) | map({k: (.[0] | volb), c: cell})), by_fav: ($F | group_by(favb) | map({k: (.[0] | favb), c: cell})), by_s: ($F | group_by(.s) | map({k: .[0].s, c: cell})), ladder: {R0_all: ($F | cell), R1_p93: ($F | map(select(.p >= 0.93)) | cell), R2_p93_noqc: ($F | map(select(.p >= 0.93 and .qc != 1)) | cell), R3_p93_noqc_vol5: ($F | map(select(.p >= 0.93 and .qc != 1 and .vol4 >= 5)) | cell), R4_R2_one_per_team: ($F | map(select(.p >= 0.93 and .qc != 1)) | onepertm | cell), R5_p96_noqc: ($F | map(select(.p >= 0.96 and .qc != 1)) | cell), R6_p96_noqc_one_per_team: ($F | map(select(.p >= 0.96 and .qc != 1)) | onepertm | cell)}, band_x_qc: ($F | group_by([band, .qc]) | map({k: [(.[0] | band), .[0].qc], c: cell})), band_by_s: ($F | group_by([band, .s]) | map({k: [(.[0] | band), .[0].s], n: length, hit: ((map(.y) | add) / length | r4), p: ((map(.p) | add) / length | r4)}))}' /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/legs.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/floor_cells.json
```

`cell`: `n`, `C` week clusters, mean rating `p`, `hit`, `gap` = hit − rating, week-clustered `se` of the gap, `brier`.

### P4. Block replay

```
jq -s -c 'def r4: (. * 10000 | round / 10000); def blocks($k; keyf): reduce (sort_by(0 - .p))[] as $l ([]; (first(range(0; length) as $i | select((.[$i] | length) < $k and (any(.[$i][]; keyf == ($l | keyf)) | not)) | $i) // null) as $i | if $i == null then . + [[$l]] else .[$i] += [$l] end) | map(select(length == $k)); def stat: (length) as $n | if $n == 0 then null else (map(.ah) | add) as $H | (map(.pr) | add) as $P | (group_by(.wk) | map((map(.ah - .pr) | add) - length * (($H - $P) / $n))) as $cl | ($cl | length) as $C | {blocks: $n, weeks: $C, prod_rated: ($P / $n | r4), all_hit: ($H / $n | r4), gap: (($H - $P) / $n | r4), se: ((($cl | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n | r4), mean_miss: ((map(.ms) | add) / $n | r4), two_plus_miss: ((map(select(.ms >= 2)) | length) / $n | r4)} end; def bs: map({wk: .[0].wk, ah: (map(.y) | min), pr: (reduce .[].p as $p (1; . * $p)), ms: (map(1 - .y) | add)}); (map(select(.rg == "F90" and .p >= 0.93))) as $F | [(2, 3, 4) as $k | {k: $k, stack_same_team: ($F | group_by(.g + "|" + .tm) | map(blocks($k; .pid + .mk)) | add | bs | stat), stack_same_team_distinct_players: ($F | group_by(.g + "|" + .tm) | map(blocks($k; .pid)) | add | bs | stat), same_game_one_per_team: (if $k == 2 then ($F | group_by(.g) | map(blocks($k; .tm)) | add | bs | stat) else null end), week_no_cap: ($F | group_by(.wk) | map(blocks($k; .pid + .mk)) | add | bs | stat), week_one_per_player: ($F | group_by(.wk) | map(blocks($k; .pid)) | add | bs | stat), week_one_per_team: ($F | group_by(.wk) | map(blocks($k; .g + "|" + .tm)) | add | bs | stat), week_one_per_game: ($F | group_by(.wk) | map(blocks($k; .g)) | add | bs | stat)}] | .[]' /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/legs.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/block_replay.jsonl
```

`blocks($k; keyf)`: legs in rating order, first-fit into blocks of `$k` in which no two legs share `keyf`; only complete blocks count.

### P5. Pool join

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-219_scripts/shadow_nfl03_week16.jsonl /workspace/master-betting/data/prewarm_pool/pool_20261227T0805.json | jq -s -c 'def nk: ascii_downcase | gsub(" (jr\\.?|sr\\.?|ii|iii|iv)$"; "") | gsub("[^a-z]"; ""); (reduce (.[] | select(.schema != null)) as $s ({}; .[$s.player | nk] = $s)) as $S | (.[] | select(.legs != null)) as $P | $P.legs | map(select(.ticker | test("NFLREC"))) | map(. as $l | $S[($l.player // "") | nk] as $s | {tk: $l.ticker, gk: $l.game_key, pl: $l.player, mk: (if ($l.series | test("YDS")) then "recy" else "rec" end), rung: $l.rung, side: $l.side, ask: $l.side_ask, bid: $l.side_bid, mid: (($l.side_ask + $l.side_bid) / 2), start: $l.start_utc, phase: $l.phase, sh: (if $s == null then null else {tm: $s.team, opp: $s.opp, pos: $s.pos, status: $s.status, vol4: $s.box.vol4, third: $s.box.catch_heat_third, prof: $s.box.profile_cold_catch, qb: $s.qb.prev_game_passer, ect: $s.exp_catchable_tgts, kick: $s.kickoff_utc} end)}) | .[]' > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/pool_0805_join.jsonl
```

### P6. First ticket audit

```
grep -h -E "NFLREC" /workspace/master-betting/research/loss_autopsy/legs_all.jsonl | jq -s -c 'def tmof: (.ticker | split("-")) as $s | ($s[1][7:]) as $gm | ($s[2] | gsub("[0-9]"; "")) as $pn | (if ($gm | startswith($pn[0:3])) then $pn[0:3] elif ($gm | endswith($pn[0:3])) then $pn[0:3] else $pn[0:2] end); map(. + {tm: tmof, gm: (.ticker | split("-")[1]), prot: (.ticker | test("PROT")), pl: (.ticker | split("-")[2])}) | {tickets: (group_by(.combo) | length), legs: length, uniq: (map(.ticker + .side) | unique | length), side: (group_by(.side) | map([.[0].side, length, (map(select(.result == "hit")) | length)])), yes_prot: (map(select(.side == "yes")) | group_by(.prot) | map([.[0].prot, length, (map(select(.result == "hit")) | length)])), res_vals: (map(.result) | group_by(.) | map([.[0], length])), per_ticket: (group_by(.combo) | map({d: .[0].date, n: length, won: .[0].ticket_won, nl: .[0].ticket_n_legs, miss_rec: (map(select(.result == "miss")) | length), max_same_tm: (group_by(.gm + .tm) | map(length) | max), max_same_pl: (group_by(.gm + .pl) | map(length) | max), same_tm_groups: (group_by(.gm + .tm) | map(select(length > 1) | {tm: .[0].tm, n: length, players: (map(.pl) | unique | length), miss: (map(select(.result == "miss")) | length), sides: (map(.side) | unique)}))}))}' > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/real_ticket_audit.json
```

### P7. Rung offsets and all-rung bands

```
jq -s -c 'def r4: (. * 10000 | round / 10000); def cell: (length) as $n | if $n == 0 then null else ((map(.y) | add) / $n) as $h | ((map(.p) | add) / $n) as $p | (group_by(.wk) | map((map(.y - .p) | add) - length * ($h - $p))) as $cl | ($cl | length) as $C | {n: $n, C: $C, p: ($p | r4), hit: ($h | r4), gap: (($h - $p) | r4), se: (if $C > 1 then ((($cl | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n | r4) else null end), brier: ((map((.y - .p) * (.y - .p)) | add) / $n | r4)} end; def band: if .p < 0.90 then "0_lt0.90" elif .p < 0.93 then "a_0.90-0.93" elif .p < 0.96 then "b_0.93-0.96" elif .p < 0.98 then "c_0.96-0.98" else "d_0.98+" end; (map(select(.mk != null and .s >= 2023) | . as $r | ([range(0; 6)] | map(select($r.p2[.] >= 0.9)) | max) as $jf | ([range(2; 7)] | map(select($r.p2[.] <= 0.1)) | min) as $jc | ((if $jf != null then ((0 - 2), (0 - 1), 0, 1) as $o | ($jf + $o) as $j | select($j >= 0 and $j <= 6) | {t: "F", o: $o, j: $j, p: $r.p2[$j], y: $r.y[$j]} else empty end), (if $jc != null then ((0 - 1), 0, 1, 2) as $o | ($jc + $o) as $j | select($j >= 0 and $j <= 6) | {t: "C", o: $o, j: $j, p: (1 - $r.p2[$j]), y: (1 - $r.y[$j])} else empty end)) | . + {mk: $r.mk, k: $r.k, s: $r.s, wk: ($r.s * 100 + $r.w), pid: $r.pid, g: $r.g, tm: $r.tm})) as $L | {by_offset: ($L | group_by([.t, .o]) | map({t: .[0].t, o: .[0].o, c: cell})), floor_all_rungs_by_band: ($L | map(select(.t == "F" and .o <= 0)) | group_by(band) | map({b: (.[0] | band), c: cell})), floor_all_rungs_by_band_mk: ($L | map(select(.t == "F" and .o <= 0)) | group_by([.mk, band]) | map({mk: .[0].mk, b: (.[0] | band), c: cell})), floor_deep_by_s: ($L | map(select(.t == "F" and .o < 0 and .p >= 0.96)) | group_by(.s) | map({s: .[0].s, c: cell})), ceil_all_rungs_by_band: ($L | map(select(.t == "C" and .o >= 0)) | group_by(band) | map({b: (.[0] | band), c: cell})), rung_idx_floor: ($L | map(select(.t == "F" and .o == 0)) | group_by([.mk, .j]) | map([.[0].mk, .[0].j, length]))}' /workspace/master-betting/research/claude_architect/reports/CLA-129_scripts/j3.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/rung_offset_cells.json
```

Offset `o`: 0 = the chosen rung (highest floor rung rated 0.90+, or lowest ceiling rung rated 0.10 or less); for floors −1 and −2 are safer and +1 is tighter; for ceilings +1 and +2 are safer and −1 is tighter. Rungs by index: yards 15, 25, 40, 50, 75, 100, 125; receptions 2, 3, 4, 5, 6, 8, 10.

### P8. Ordering tests

```
jq -s -c 'def r4: (. * 10000 | round / 10000); def hs: (map(.y) | add // 0); def cmp(fa; fb): (group_by(.wk) | map({a: fa, b: fb})) as $W | ($W | map(.a | length) | add) as $NA | ($W | map(.b | length) | add) as $NB | ($W | map(.a | hs) | add) as $HA | ($W | map(.b | hs) | add) as $HB | ($HA / $NA) as $ra | ($HB / $NB) as $rb | ($W | map(((.a | hs) - $ra * (.a | length)) / $NA - ((.b | hs) - $rb * (.b | length)) / $NB)) as $cl | ($cl | length) as $C | (($cl | map(. * .) | add) * $C / ($C - 1) | sqrt) as $se | {a: {n: $NA, hit: ($ra | r4), p: (($W | map(.a | map(.p) | add // 0) | add) / $NA | r4)}, b: {n: $NB, hit: ($rb | r4), p: (($W | map(.b | map(.p) | add // 0) | add) / $NB | r4)}, diff_b_minus_a: (($rb - $ra) | r4), se: ($se | r4), t: (($rb - $ra) / $se * 100 | round / 100), weeks: $C}; def flg: (if .h3 == "cold" or .prof == 1 then 1 else 0 end); def one: group_by(.g + "|" + .tm) | map(max_by(.p)); (map(select(.rg == "C90" and .p < 0.95))) as $C | (map(select(.rg == "C90"))) as $CA | (map(select(.rg == "F90"))) as $F | (map(select(.rg == "B5"))) as $B | {ceil_9095_top8_rating_vs_unflagged_first: ($C | cmp(sort_by(0 - .p) | .[0:8]; sort_by([flg, (0 - .p)]) | .[0:8])), ceil_9095_top16_rating_vs_unflagged_first: ($C | cmp(sort_by(0 - .p) | .[0:16]; sort_by([flg, (0 - .p)]) | .[0:16])), ceil_9095_recy_top8: ($C | map(select(.mk == "recy")) | cmp(sort_by(0 - .p) | .[0:8]; sort_by([flg, (0 - .p)]) | .[0:8])), ceil_all_top8_rating_vs_unflagged_first: ($CA | cmp(sort_by(0 - .p) | .[0:8]; sort_by([flg, (0 - .p)]) | .[0:8])), ceil_9095_all_vs_unflagged_only: ($C | cmp(.; map(select(flg == 0)))), floor_top6_one_per_team_vs_qc_veto: ($F | cmp(one | sort_by(0 - .p) | .[0:6]; map(select(.qc != 1)) | one | sort_by(0 - .p) | .[0:6])), floor_top6_vs_te_first: ($F | cmp(one | sort_by(0 - .p) | .[0:6]; one | sort_by([(if .k == "TE" then 0 else 1 end), (0 - .p)]) | .[0:6])), floor_all_vs_no_qc: ($F | cmp(.; map(select(.qc != 1)))), floor_all_vs_fav_only: ($F | cmp(.; map(select(.fav > 0)))), b5_all_vs_not_hot: ($B | cmp(.; map(select(.h3 != "hot")))), b5_top4_vs_not_hot_top4: ($B | cmp(sort_by(0 - .p) | .[0:4]; map(select(.h3 != "hot")) | sort_by(0 - .p) | .[0:4]))}' /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/legs.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/ordering_tests.json
```

`cmp(fa; fb)`: per week, selection `fa` against selection `fb`; pooled hit rates, their difference and its week-clustered standard error. Eleven comparisons were run; count all eleven in the multiple-testing ledger.

### P9. Second ticket audit

```
grep -h -E "NFLREC" /workspace/master-betting/research/loss_autopsy/legs_all.jsonl | jq -s -c 'def tmof: (.ticker | split("-")) as $s | ($s[1][7:]) as $gm | ($s[2] | gsub("[0-9]"; "")) as $pn | (if ($gm | startswith($pn[0:3])) then $pn[0:3] elif ($gm | endswith($pn[0:3])) then $pn[0:3] else $pn[0:2] end); map(. + {tm: tmof, gm: (.ticker | split("-")[1]), prot: (.ticker | test("PROT")), pl: (.ticker | split("-")[2]), hit: (if .result == "hit" then 1 else 0 end)}) as $A | ($A | unique_by(.ticker + .side)) as $U | {uniq_by_side_prot: ($U | group_by([.side, .prot]) | map({side: .[0].side, prot: .[0].prot, legs: length, player_games: (map(.gm + .pl) | unique | length), hits: (map(.hit) | add), ask_n: (map(select(.ask != null)) | length), ask_mean: ((map(select(.ask != null) | .ask)) | if length > 0 then (add / length * 1000 | round / 1000) else null end)})), yes_same_player_pairs: ($U | map(select(.side == "yes")) | group_by(.gm + .pl) | map(select(length > 1) | {pl: .[0].pl, n: length, hits: (map(.hit) | add)})), yes_team_games: ($U | map(select(.side == "yes")) | group_by(.gm + .tm) | map({tm: (.[0].gm + ":" + .[0].tm), legs: length, players: (map(.pl) | unique | length), miss: (map(1 - .hit) | add), miss_players: (map(select(.hit == 0) | .pl) | unique | length)})), tickets: ($A | group_by(.combo) | map({d: .[0].date, won: .[0].ticket_won, nl: .[0].ticket_n_legs, nmiss: .[0].ticket_n_missed, rec_legs: length, rec_yes: (map(select(.side == "yes")) | length), rec_miss: (map(1 - .hit) | add), yes_nonprot: (map(select(.side == "yes" and (.prot | not))) | length), max_per_player: (group_by(.gm + .pl) | map(length) | max), max_per_team: (group_by(.gm + .tm) | map(length) | max), max_yes_per_team: ((map(select(.side == "yes")) | group_by(.gm + .tm) | map(length) | max) // 0)}))}' > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/real_ticket_audit2.json
```

### P10. Volume lookup

```
jq -s -c 'def r4: (. * 10000 | round / 10000); def vb: if .vol4 < 4 then "a_3-4" elif .vol4 < 5 then "b_4-5" elif .vol4 < 6 then "c_5-6" elif .vol4 < 7 then "d_6-7" elif .vol4 < 8 then "e_7-8" elif .vol4 < 10 then "f_8-10" else "g_10+" end; def cellq: (length) as $n | if $n == 0 then null else ((map(.y) | add) / $n) as $h | ((map(.q) | add) / $n) as $p | (group_by(.wk) | map((map(.y - .q) | add) - length * ($h - $p))) as $cl | ($cl | length) as $C | {n: $n, C: $C, q: ($p | r4), hit: ($h | r4), gap: (($h - $p) | r4), se: (if $C > 1 then ((($cl | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n | r4) else null end), brier_q: ((map((.y - .q) * (.y - .q)) | add) / $n | r4), brier_p2: ((map((.y - .p2) * (.y - .p2)) | add) / $n | r4), p2: ((map(.p2) | add) / $n | r4)} end; (map(select(.mk != null) | . as $r | range(0; 3) as $j | {mk: $r.mk, j: $j, k: $r.k, s: $r.s, wk: ($r.s * 100 + $r.w), vb: ($r | vb), y: $r.y[$j], p2: $r.p2[$j]})) as $L | ([(2023, 2024, 2025, 2026) as $S | ($L | map(select(.s < $S)) | group_by([.mk, .j, .vb]) | map({key: (.[0].mk + "|" + (.[0].j | tostring) + "|" + .[0].vb), value: {n: length, r: (((map(.y) | add) + 18) / (length + 20))}}) | from_entries) as $T | $L[] | select(.s == $S) | . + {qq: ($T[.mk + "|" + (.j | tostring) + "|" + .vb] // null)} | select(.qq != null and .qq.n >= 50) | {s, wk, mk, j, vb, y, p2, q: .qq.r}]) as $W | {table: ($L | map(select(.s >= 2023)) | group_by([.mk, .j, .vb]) | map([.[0].mk, .[0].j, .[0].vb, length, ((map(.y) | add) / length | r4), ((map(.p2) | add) / length | r4)])), wf_bands: ($W | group_by(if .q < 0.9 then "0_lt0.90" elif .q < 0.93 then "a_0.90-0.93" elif .q < 0.96 then "b_0.93-0.96" else "c_0.96+" end) | map({b: (.[0] | if .q < 0.9 then "0_lt0.90" elif .q < 0.93 then "a_0.90-0.93" elif .q < 0.96 then "b_0.93-0.96" else "c_0.96+" end), c: cellq})), wf_q96_by_s: ($W | map(select(.q >= 0.96)) | group_by(.s) | map({s: .[0].s, c: cellq})), wf_q96_cells: ($W | map(select(.q >= 0.96)) | group_by([.mk, .j, .vb]) | map([.[0].mk, .[0].j, .[0].vb, length, ((map(.y) | add) / length | r4)])), wf_all: ($W | cellq)}' /workspace/master-betting/research/claude_architect/reports/CLA-129_scripts/j3.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/volume_lookup.json
```

`table` rows: `[market, rung index, vol4 band, n, hit, mean model rating]`, seasons 2023–2026. Walk-forward rate for a test season = (hits + 18) / (n + 20) over earlier seasons, used when the cell has 50 or more earlier legs.

### P11. Teammate multi-miss tail

```
jq -s -c 'def r4: (. * 10000 | round / 10000); def pb: (map(.p)) as $p | (reduce $p[] as $x (1; . * $x)) as $p0 | ([range(0; $p | length) as $i | (1 - $p[$i]) * (reduce ([range(0; $p | length)] | map(select(. != $i)) | .[]) as $j (1; . * $p[$j]))] | add) as $p1 | {p0: $p0, p1: $p1}; def agg: (length) as $n | if $n == 0 then null else {team_games: $n, players_mean: ((map(.n) | add) / $n | r4), all_hit: ((map(select(.m == 0)) | length) / $n | r4), exp_all_hit: ((map(.p0) | add) / $n | r4), one_miss: ((map(select(.m == 1)) | length) / $n | r4), exp_one_miss: ((map(.p1) | add) / $n | r4), two_plus: ((map(select(.m >= 2)) | length) / $n | r4), exp_two_plus: ((map(1 - .p0 - .p1) | add) / $n | r4), n_two_plus: (map(select(.m >= 2)) | length), exp_n_two_plus: ((map(1 - .p0 - .p1) | add) | r4)} end; (map(select(.rg == "F90")) | group_by(.g + "|" + .tm) | map((group_by(.pid) | map(max_by(.p))) as $pl | select(($pl | length) >= 2) | ($pl | pb) as $e | {g: .[0].g, tm: .[0].tm, s: .[0].s, n: ($pl | length), m: ($pl | map(1 - .y) | add), p0: $e.p0, p1: $e.p1, qc: ($pl | map(.qc) | max), okqb: ($pl | map(.okqb) | min)})) as $T | {all: ($T | agg), n3plus: ($T | map(select(.n >= 3)) | agg), qc1: ($T | map(select(.qc == 1)) | agg), qc0: ($T | map(select(.qc != 1)) | agg), okqb0: ($T | map(select(.okqb == 0)) | agg), okqb1: ($T | map(select(.okqb == 1)) | agg), by_s: ($T | group_by(.s) | map({s: .[0].s, a: agg}))}' /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/legs.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/team_multimiss.json
```

### P12. Floors against same-game events

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-219_scripts/gm_v2.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/legs.jsonl | jq -s -c 'def r4: (. * 10000 | round / 10000); (reduce (.[] | select(.kind == "gm" and .hs != null and .tot != null)) as $g ({}; .[$g.g] = $g)) as $G | (map(select(.rg == "F90") | . as $l | $G[$l.g] as $g | select($g != null) | ($g.hs + $g.as) as $T | (if $l.tm == $g.home then ($g.hs - $g.as) else ($g.as - $g.hs) end) as $mar | (if $l.tm == $g.home then $g.sp else (0 - $g.sp) end) as $tsp | $l + {ev: {no_over_p10: (if $T < $g.tot + 10 then 1 else 0 end), yes_over_m10: (if $T > $g.tot - 10 then 1 else 0 end), no_over_p14: (if $T < $g.tot + 14 then 1 else 0 end), yes_over_m14: (if $T > $g.tot - 14 then 1 else 0 end), team_win: (if $mar > 0 then 1 else 0 end), fav_team_win: (if $tsp >= 3 then (if $mar > 0 then 1 else 0 end) else null end), team_cover_p10: (if ($mar + 10) > (0 - $tsp) then 1 else 0 end)}})) as $L | [("no_over_p10", "yes_over_m10", "no_over_p14", "yes_over_m14", "team_win", "fav_team_win", "team_cover_p10") as $e | ($L | map(select(.ev[$e] != null) | . + {z: .ev[$e]})) as $A | ($A | length) as $n | (($A | map(.z) | add) / $n) as $pz | (($A | map(.y) | add) / $n) as $py | (($A | map(.y * .z) | add) / $n) as $pj | ($A | group_by(.g) | map((map(.y * .z) | add) - (map(.y) | add) * $pz)) as $cl | ($cl | length) as $C | {ev: $e, legs: $n, games: $C, event_rate: ($pz | r4), floor_hit: ($py | r4), floor_hit_if_event: (($A | map(select(.z == 1) | .y) | add) / ($A | map(select(.z == 1)) | length) | r4), floor_hit_if_not: (($A | map(select(.z == 0) | .y) | add) / ($A | map(select(.z == 0)) | length) | r4), both: ($pj | r4), product: ($py * $pz | r4), excess: (($pj - $py * $pz) | r4), se: ((($cl | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n | r4)}] | .[]' > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/floor_vs_game_events.jsonl
```

### P13. Rule replay (walk-forward volume tiers, deepest rung)

```
jq -s -c 'def r4: (. * 10000 | round / 10000); def vb: if .vol4 < 4 then "a_3-4" elif .vol4 < 5 then "b_4-5" elif .vol4 < 6 then "c_5-6" elif .vol4 < 7 then "d_6-7" elif .vol4 < 8 then "e_7-8" elif .vol4 < 10 then "f_8-10" else "g_10+" end; def cellq: (length) as $n | if $n == 0 then null else ((map(.y) | add) / $n) as $h | ((map(.q) | add) / $n) as $p | (group_by(.wk) | map((map(.y - .q) | add) - length * ($h - $p))) as $cl | ($cl | length) as $C | {n: $n, C: $C, q: ($p | r4), hit: ($h | r4), gap: (($h - $p) | r4), se: (if $C > 1 then ((($cl | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n | r4) else null end), brier_q: ((map((.y - .q) * (.y - .q)) | add) / $n | r4), brier_p2: ((map((.y - .p2) * (.y - .p2)) | add) / $n | r4), p2: ((map(.p2) | add) / $n | r4)} end; (map(select(.mk != null) | {mk, k, s, wk: (.s * 100 + .w), g, tm, pid, vol4, vb: vb, y: .y[0], p2: .p2[0]})) as $L | ([(2023, 2024, 2025, 2026) as $S | ($L | map(select(.s < $S)) | group_by([.mk, .vb]) | map({key: (.[0].mk + "|" + .[0].vb), value: {n: length, r: (((map(.y) | add) + 18) / (length + 20))}}) | from_entries) as $T | $L[] | select(.s == $S) | . + {qq: $T[.mk + "|" + .vb]} | select(.qq != null and .qq.n >= 50) | . + {q: .qq.r, tier: (if .qq.r >= 0.94 then "ANCHOR" elif .qq.r >= 0.915 then "SUPPORT" else "NONE" end)} | del(.qq)]) as $W | ($W | map(select(.tier != "NONE"))) as $E | {by_tier: ($W | group_by(.tier) | map({t: .[0].tier, c: cellq})), by_tier_s: ($E | group_by([.tier, .s]) | map({t: .[0].tier, s: .[0].s, c: cellq})), by_tier_mk: ($E | group_by([.tier, .mk]) | map({t: .[0].tier, mk: .[0].mk, c: cellq})), by_tier_vb: ($E | group_by([.tier, .mk, .vb]) | map({t: .[0].tier, mk: .[0].mk, vb: .[0].vb, c: cellq})), elig_by_p2: ($E | group_by(if .p2 >= 0.96 then "p2_96+" elif .p2 >= 0.93 then "p2_93-96" else "p2_lt93" end) | map({b: (.[0] | if .p2 >= 0.96 then "p2_96+" elif .p2 >= 0.93 then "p2_93-96" else "p2_lt93" end), c: cellq})), vol8_all_static: ($W | map(select(.vol4 >= 8)) | cellq), vol10_all_static: ($W | map(select(.vol4 >= 10)) | cellq), picks_top2: ($E | group_by(.wk) | map((group_by(.pid) | map(max_by(.q))) | (group_by(.g + "|" + .tm) | map(max_by(.q))) | sort_by(0 - .q) | .[0:2]) | {weeks: length, legs: (map(length) | add), hit: ((map(map(.y) | add) | add) / (map(length) | add) | r4), pairs: (map(select(length == 2)) | length), both_hit: ((map(select(length == 2 and (map(.y) | add) == 2)) | length) / (map(select(length == 2)) | length) | r4), prod_q: ((map(select(length == 2) | .[0].q * .[1].q) | add) / (map(select(length == 2)) | length) | r4)}), one_per_player_elig: ($E | group_by(.g + "|" + .pid) | map(max_by(.q)) | cellq), one_per_team_elig: ($E | group_by(.g + "|" + .tm) | map(max_by(.q)) | cellq)}' /workspace/master-betting/research/claude_architect/reports/CLA-129_scripts/j3.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/rule_replay.json
```

### P14. Stage S1: leg rules on the pool

```
cat /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/volume_lookup.json /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/pool_0805_join.jsonl | jq -s -c '<body of s1_leg_rules.jq, comment lines removed>' > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/shadow_legrules_dec27_0805.jsonl
```

The body is the last line of `s1_leg_rules.jq`, character for character.

### P15. Stage S3: ticket lint

```
grep -h -E "NFLREC" /workspace/master-betting/research/loss_autopsy/legs_all.jsonl | jq -s -c '<body of s3_ticket_lint.jq, comment lines removed>' > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/ticket_lint.json
```

The body is the last line of `s3_ticket_lint.jq`, character for character.

### P16a. Tier rows

```
jq -s -c 'def vb: if .vol4 < 4 then "a_3-4" elif .vol4 < 5 then "b_4-5" elif .vol4 < 6 then "c_5-6" elif .vol4 < 7 then "d_6-7" elif .vol4 < 8 then "e_7-8" elif .vol4 < 10 then "f_8-10" else "g_10+" end; (map(select(.mk != null) | {mk, k, s, wk: (.s * 100 + .w), g, tm, pid, nm, vol4, vb: vb, y: .y[0], p2: .p2[0]})) as $L | (2023, 2024, 2025, 2026) as $S | ($L | map(select(.s < $S)) | group_by([.mk, .vb]) | map({key: (.[0].mk + "|" + .[0].vb), value: {n: length, r: (((map(.y) | add) + 18) / (length + 20))}}) | from_entries) as $T | $L[] | select(.s == $S) | . + {qq: $T[.mk + "|" + .vb]} | select(.qq != null and .qq.n >= 50 and .qq.r >= 0.915) | . + {q: .qq.r, tier: (if .qq.r >= 0.94 then "ANCHOR" else "SUPPORT" end)} | del(.qq)' /workspace/master-betting/research/claude_architect/reports/CLA-129_scripts/j3.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/wf_floor_tiers.jsonl
```

### P16b. Stage S2: assembly replay

```
jq -s -c '<body of s2_assemble.jq, comment lines removed>' /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/wf_floor_tiers.jsonl > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/assembly_replay.json
```

The body is the last line of `s2_assemble.jq`, character for character.

### P17. Placed YES legs against the volume rule

```
cat /workspace/master-betting/research/loss_autopsy/legs_all.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-219_scripts/gm_v2.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-219_scripts/feat_v2.jsonl /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/volume_lookup.json | jq -s -c 'def up: ascii_upcase | gsub("[^A-Z]"; ""); def nk: (split(" ") | map(select(test("^(Jr\\.?|Sr\\.?|II|III|IV|V)$") | not))) as $p | (($p[0][0:1]) + ($p[1:] | join(""))) | up; def r3: (. * 1000 | round / 1000); def vbn($v): if $v < 4 then "a_3-4" elif $v < 5 then "b_4-5" elif $v < 6 then "c_5-6" elif $v < 7 then "d_6-7" elif $v < 8 then "e_7-8" elif $v < 10 then "f_8-10" else "g_10+" end; def cell: {legs: length, player_games: (map(.pid + .d) | unique | length), hits: (map(.y) | add // 0), hit: (if length > 0 then ((map(.y) | add) / length | r3) else null end), ask_n: (map(select(.ask != null)) | length), ask_mean: ((map(select(.ask != null) | .ask)) | if length > 0 then (add / length | r3) else null end), q_mean: ((map(select(.q != null) | .q)) | if length > 0 then (add / length | r3) else null end)}; (map(select(type == "object" and has("table"))) | .[0].table | reduce .[] as $r ({}; .[$r[0] + "|" + ($r[1] | tostring) + "|" + $r[2]] = $r[4])) as $T | (reduce (.[] | select(.kind == "gm")) as $g ({}; .[$g.g] = $g.day)) as $DAY | (reduce (.[] | select(.kind == "f2")) as $f ({}; .[$DAY[$f.g] + "|" + ($f.nm | nk)] = $f)) as $F | {JAN: "01", FEB: "02", SEP: "09", OCT: "10", NOV: "11", DEC: "12"} as $MO | (map(select(.ticker != null and (.ticker | test("NFLREC")) and .side == "yes")) | group_by(.ticker) | map(. as $rows | $rows[0] as $l | ($l.ticker | split("-")) as $sg | ($sg[1]) as $ev | ("20" + $ev[0:2] + "-" + $MO[$ev[2:5]] + "-" + $ev[5:7]) as $d | ($ev[7:]) as $gm | ($sg[2] | gsub("[0-9]"; "")) as $pn | (if ($gm | startswith($pn[0:3])) or ($gm | endswith($pn[0:3])) then $pn[3:] else $pn[2:] end) as $nk | ($sg[3] | tonumber) as $rung | (if ($sg[0] | test("YDS")) then "recy" else "rec" end) as $mk | $F[$d + "|" + $nk] as $f | select($f != null) | (if $mk == "rec" then (if $rung <= 2 then 0 elif $rung <= 3 then 1 elif $rung <= 4 then 2 else null end) else (if $rung <= 15 then 0 elif $rung <= 25 then 1 elif $rung <= 40 then 2 else null end) end) as $ri | (if $ri != null then $T[$mk + "|" + ($ri | tostring) + "|" + vbn($f.vol4)] else null end) as $q | {tk: $l.ticker, d: $d, pid: $f.pid, nm: $f.nm, mk: $mk, rung: $rung, prot: ($sg[0] | test("PROT")), ask: ([$rows[] | .ask | select(. != null)] | .[0] // null), vol4: $f.vol4, elig: $f.elig, ri: $ri, q: $q, y: (if (if $mk == "recy" then $f.act.recy else $f.act.rec end) >= $rung then 1 else 0 end), pass: ($q != null and $q >= 0.915 and $f.elig)})) as $J | {joined_yes: ($J | length), pass: ($J | map(select(.pass)) | cell), fail: ($J | map(select(.pass | not)) | cell), fail_floor_rung: ($J | map(select((.pass | not) and .ri != null)) | cell), fail_by_q: ($J | map(select((.pass | not) and .q != null)) | group_by(if .q >= 0.85 then "q_85-91" elif .q >= 0.75 then "q_75-85" else "q_lt75" end) | map({b: (.[0] | if .q >= 0.85 then "q_85-91" elif .q >= 0.75 then "q_75-85" else "q_lt75" end), c: cell})), prot_split_fail: ($J | map(select(.pass | not)) | group_by(.prot) | map({prot: .[0].prot, c: cell})), ask_ge90_fail: ($J | map(select((.pass | not) and .ask != null and .ask >= 0.90)) | cell), rows_pass: ($J | map(select(.pass) | [.nm, .mk, .rung, .ask, .vol4, .q, .y]))}' > /workspace/master-betting/research/claude_architect/reports/CLA-314_scripts/real_yes_volume_rule.json
```

The outcome is regraded from the box (`act` ≥ rung), which avoids the ledger's cash-out trap. The name key shares the `tmof` fault listed as defect 12.

### P18. Arithmetic

```
jq -n -c 'def r4: (. * 10000 | round / 10000); def lg: log; {eff: [([0.93, 0.955], [0.93, 0.90], [0.95, 0.9361], [0.96, 0.9637], [0.96, 0.9361], [0.95, 0.8717], [0.92, 0.927]) as $x | {ask: $x[0], q: $x[1], mult_gain: (1 / $x[0] | r4), eff: ((($x[0] | lg) / ($x[1] | lg)) | r4)}], floors_cost: [(1, 2, 3, 4) as $k | {k: $k, q9361: (pow(0.9361; $k) | r4), q9637: (pow(0.9637; $k) | r4), q927: (pow(0.927; $k) | r4)}], dabble16: [([16, 0.97, 0, 0], [14, 0.97, 2, 0.9361], [14, 0.97, 2, 0.9637], [12, 0.97, 4, 0.9361], [14, 0.97, 2, 0.8717]) as $c | {base_legs: $c[0], base_q: $c[1], rec_legs: $c[2], rec_q: $c[3], p16: ((pow($c[1]; $c[0]) * (if $c[2] > 0 then pow($c[3]; $c[2]) else 1 end)) | r4)}], same_player_pair: {two_indep: (0.9229 * 0.9229 | r4), observed_both: 0.8969, implied_second_leg: (0.8969 / 0.9229 | r4)}, wave: {p_one_miss_kills_all_four_shared: (1 - 0.9361 | r4), p_any_of_four_distinct: (1 - pow(0.9361; 4) | r4), p_all_four_distinct_miss: (pow(1 - 0.9361; 4))}, se_pairs70: ((0.8143 * 0.1857 / 70 | sqrt) | r4)}'
```

`eff` = ln(ask) / ln(q): the share of a leg's hit-probability cost that its multiplier pays back (1.0 = fair, above 1 = the leg adds more multiplier than it costs).

### Print-only passes (no file)

Three passes printed to screen and saved nothing: the pool inspection (`top_keys`, series counts of `pool_20261227T0805.json`), the list of pool legs at 90c or higher with shadow fields, and the Dec 21 check (`feat_v2.jsonl` rows for `2026_15_NE_KC` plus the count of tickets carrying Chiefs YES legs: 87 rows, 17 tickets on that game, 14 with a Chiefs YES leg, 11 with a Chiefs YES miss).

### D1. S1 with the fixes (defects 1 and 3)

Same command as P14 with three changes in the body, output to `shadow_legrules_dec27_0805_fixed.jsonl`:

- `team`, `vol4` and the three `notes` fields use `(if $l.sh == null then null else $l.sh.<field> end)` in place of `($l.sh.<field> // null)`.
- The margin veto reads `((($q - $l.ask) * 10000 | round) < (0 - 100))`.

Comparison with the as-run file: 99 of 99 tickers paired, 0 differences in decision, veto codes, review codes, tier, `q_vol`, margin, `p_book`, team or `vol4`; 54 rows differ in `notes` (`profile_cold_catch` false where the as-run file has null).

### D2. S2 with tier-first choice and an explicit tie-break (defects 8 and 9)

Same command as P16b with one changed definition, output to `assembly_replay_fixed.json`:

```
def cand: group_by(.pid) | map(max_by([(if .tier == "ANCHOR" then 1 else 0 end), .p2])) | sort_by([(if .tier == "ANCHOR" then 0 else 1 end), (0 - .p2), (0 - .vol4), .pid]);
```

Picks differ in 54 of 70 weeks and the candidate set in 18. Legs and hits per ticket are the same under both orders: 1000x 67 of 68, 500x 62 of 65, 250x 107 of 113, 100x 135 of 139; the misses fall in the same 12 weeks; weeks by tickets hurt stay 58 / 10 / 2. The summed rating of the 250x legs moves from 109.7145 to 109.7153. Week 202615 is identical. Two legs from one offense appear in the same wave in 21 of 70 weeks under the caps.

### D3. Probes behind the defect table

Three print-only probes: S1 inputs and outputs (false notes, null quotes, kickoff agreement, nearest margin 0.0011, rung counts); S3 team keys per game (10 keys, all correct, 34 combos, 33 tags, no repeated leg inside a ticket); S2 inputs (266 mixed-tier player-weeks, all 2023; 12 within-player rating ties; 26 rows with `p2` exactly 0.96 or 0.93, which the `>=` gates admit).
