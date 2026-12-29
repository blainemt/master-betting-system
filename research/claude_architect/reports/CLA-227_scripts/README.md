# CLA-227 helper files and programs (catalog NFL-11: receiver drops, contested targets, route role)

Read-only against repo data; writes only into this folder. Run from the repo root.

**What ran and what did not.** Every number in the report came from the `jq` programs below, executed on 2026-12-27. `receiver_role_shadow.py` and `test_receiver_role_shadow.py` are a standard-library port and its tests; **neither has been executed** (the parallel runner refused `python3`). The first job for whoever picks this up is `python3 -m unittest test_receiver_role_shadow -v` from this folder.

The runner also refuses `jq -f`, so each `.jq` file here was executed by pasting its one-line body inline. Where `jq -f` is allowed the commands are as written below. Programs contain no apostrophes and are one line each.

`D` below stands for `research/claude_architect/reports/CLA-227_scripts`.

## Inputs

| Path | Use |
|---|---|
| `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | nflverse weekly player rows (stage A) |
| `research/claude_architect/reports/CLA-224_scripts/sn.jsonl` | offensive snap share `op` by game, team, name key (2020 to week 16 of 2026) |
| `research/claude_architect/reports/CLA-223_scripts/roster_latest.jsonl` | week-16 roster: GSIS id, team, position, status, ESPN athlete id |
| `research/claude_architect/reports/CLA-218_scripts/shadow_nfl02_upcoming.jsonl` | ESPN event ids, Kalshi team strings and kickoffs for the ten games not yet started |
| `research/claude_architect/reports/CLA-137_scripts/pff11.jsonl` | the one PFF receiving snapshot (captured 2026-12-26 17:25 UTC), flattened |
| `research/claude_architect/reports/CLA-137_scripts/jr.jsonl` | 9,366 WR/TE player-games per market with CLA-081 walk-forward rung probabilities `p2`, outcomes `y` and the validated twins `tw` |
| `research/claude_architect/reports/CLA-133_scripts/real_legs.jsonl` | 137 placed Kalshi NFL receiving legs (Dec 14 to 25) |
| `data/raw/weekend_football/20261226T1820/*.json` | Kalshi NFL quote capture, 2026-12-26 18:25 UTC |

## Outputs

| File | Rows | What |
|---|---:|---|
| `stage_a_rp.jsonl` | 35,593 | receiver rows; byte-identical to `CLA-137_scripts/rp.jsonl` |
| `stage_b_asof.jsonl` | 15,892 | row 1 `{kind:"curves"}`; 15,516 `hist` rows (every WR/TE player-game 2022 to 2026 with its as-of window `tw` and same-game line `act`); 343 `slate` rows (week 16 of 2026); 32 `team` rows |
| `curves_frozen.json` | 1 | row 1 of the above: expected catch rate and YAC per catch by position and depth bin, fitted on 2020 to 2021 |
| `thresholds_wf.jsonl` | 10 | flag cuts for seasons 2023 to 2027, each from earlier seasons only |
| `shadow_nfl11_2026w16.jsonl` | 188 | **the shadow feed**, schema `cla227.nfl11.v1`: 178 player rows, 10 game rows |
| `wf_legs.jsonl` | 34,428 | walk-forward legs 2023 to 2026 in ten classes with flags under prior-season cuts |
| `wf_flag_cells.jsonl` | 50 | flag x class: counts, hit rate, mean rating, Brier, week-clustered gap, stratified gap, walk-forward shift |
| `wf_selection.jsonl` | 7 | weekly top-N selection with and without the skip rule |
| `real_legs_flags.json` | 1 | placed-leg cells by flag |
| `rec_quotes.jsonl` | 2,210 | Kalshi `KXNFLREC` / `KXNFLRECYDS` quotes from the capture |
| `forward_seed_2026w16.jsonl` | 1,741 | schema `cla227.nfl11.fwd.v1`: each active quote on the ten games joined to its feed row, `result: null` |
| `games_upcoming.jsonl` | 10 | game key table |
| `tests/` | – | real-slice fixtures for TB at ATL and the rows the jq stages wrote for them |

## Stage A: parse (`stage_a_parse.jq`)

```
cat data/raw/nfl_week_2020.csv data/raw/nfl_week_2021.csv data/raw/nfl_week_2022.csv data/raw/nfl_week_2023.csv data/raw/nfl_week_2024.csv data/raw/nfl_week_2025.csv data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -c -f D/stage_a_parse.jq > D/stage_a_rp.jsonl
```

## Stage B: as-of twins (`stage_b_asof.jq`)

```
cat D/stage_a_rp.jsonl research/claude_architect/reports/CLA-224_scripts/sn.jsonl | jq -s -c -f D/stage_b_asof.jq > D/stage_b_asof.jsonl
```

- The slate week is the literal `202616` near the start of the program; change it for another week.
- If the input holds a `{kind:"curves"}` row the program uses it (frozen curves); otherwise it fits the curves on seasons up to 2021. The fixture run passes `curves_frozen.json` first.
- Snap rows join on game + team + name key. The CLA-137 table joined on game + name key; the change moved 7 of 9,277 player-games.
- As-of guards: window = `select(.t < $t and .s >= $s - 1) | .[-8:]`; team twin = games with `.t < $SW`.

## Thresholds (walk-forward)

```
jq -s -c 'def pct($p): sort as $a | ($a | length) as $n | if $n == 0 then null else $a[(($n - 1) * $p | floor)] end; def r3: (. * 1000 | round) / 1000; (map(select(.mk == "recy" and .tw != null))) as $R | [(2023, 2024, 2025, 2026, 2027) as $S | ("WR", "TE") as $k | ($R | map(select(.s < $S and .k == $k))) as $b | {season: $S, pos: $k, n: ($b | length), adot_p67: ($b | map(.tw.adot) | pct(0.67) | r3), adot_p33: ($b | map(.tw.adot) | pct(0.33) | r3), snsh_p10: ($b | map(.tw.snsh | select(. != null)) | pct(0.10) | r3), crel_p10: ($b | map(.tw.crel) | pct(0.10) | r3), yacoe_p67: ($b | map(.tw.yacoe) | pct(0.67) | r3), croe_p33: ($b | map(.tw.croe) | pct(0.33) | r3)}] | .[]' research/claude_architect/reports/CLA-137_scripts/jr.jsonl > D/thresholds_wf.jsonl
```

## Stage C: shadow rows (`stage_c_shadow.jq`)

```
cat D/thresholds_wf.jsonl D/stage_b_asof.jsonl research/claude_architect/reports/CLA-223_scripts/roster_latest.jsonl D/games_upcoming.jsonl research/claude_architect/reports/CLA-137_scripts/pff11.jsonl | jq -s -c -f D/stage_c_shadow.jq > D/shadow_nfl11_2026w16.jsonl
```

Literals to change per slate: `202616` (slate week), `.season == 2026` (threshold row), `"2026-12-26T17:25:38Z"` and `"2026-12-26"` (vendor capture time), `season: 2026, week: 16`.

`games_upcoming.jsonl` was made with:

```
cat research/claude_architect/reports/CLA-218_scripts/shadow_nfl02_upcoming.jsonl | jq -c '{src:"gm", g:.game_id, espn:.espn_event_id, kt:.kalshi_teams, away:.away_team, home:.home_team, gameday, gametime_et, kickoff_utc}' | sort -u > D/games_upcoming.jsonl
```

## Backtest programs

**Leg table (`wf_legs.jsonl`).** Classes: `NO_tight_<mk>` = lowest rung whose NO rating is 0.90 or more (one per player-game); `NO_r4_<mk>` = NO 75+ yards / NO 6+ receptions rated 0.90+; `NO_r5_<mk>` = NO 100+ yards / NO 8+ receptions; `YES_floor_<mk>` = 15+ yards / 2+ receptions rated 0.90+; `YES_star_<mk>` = the same rated 0.95+.

```
cat D/thresholds_wf.jsonl research/claude_architect/reports/CLA-137_scripts/jr.jsonl | jq -s -c '(reduce (.[] | select(.adot_p67 != null)) as $x ({}; .[($x.season | tostring) + $x.pos] = $x)) as $TH | .[] | select(.mk != null and .tw != null and .s >= 2023) | . as $r | $TH[($r.s | tostring) + $r.k] as $th | {deep: ($r.tw.adot >= $th.adot_p67), shallow: ($r.tw.adot < $th.adot_p33), part: (if $r.tw.snsh == null then null else ($r.tw.snsh < $th.snsh_p10) end), lowrel: ($r.tw.crel < $th.crel_p10), hiyac: ($r.tw.yacoe >= $th.yacoe_p67)} as $f | ([range(0; 7) | select((1 - $r.p2[.]) >= 0.90)] | .[0]) as $ti | ((if $ti != null then {c: ("NO_tight_" + $r.mk), i: $ti, p: (1 - $r.p2[$ti]), y: (1 - $r.y[$ti])} else empty end), (if (1 - $r.p2[4]) >= 0.90 then {c: ("NO_r4_" + $r.mk), i: 4, p: (1 - $r.p2[4]), y: (1 - $r.y[4])} else empty end), (if (1 - $r.p2[5]) >= 0.90 then {c: ("NO_r5_" + $r.mk), i: 5, p: (1 - $r.p2[5]), y: (1 - $r.y[5])} else empty end), (if $r.p2[0] >= 0.90 then {c: ("YES_floor_" + $r.mk), i: 0, p: $r.p2[0], y: $r.y[0]} else empty end), (if $r.p2[0] >= 0.95 then {c: ("YES_star_" + $r.mk), i: 0, p: $r.p2[0], y: $r.y[0]} else empty end)) | . + {b: ([(((.p - 0.90) / 0.02) | floor), 3] | min), mk: $r.mk, s: $r.s, w: $r.w, wk: ($r.s * 100 + $r.w), g: $r.g, pid: $r.pid, k: $r.k, f: $f, tw: {adot: $r.tw.adot, snsh: $r.tw.snsh, crel: $r.tw.crel, croe: $r.tw.croe, yacoe: $r.tw.yacoe}, act: $r.act, T: $r.tw.T, n: $r.tw.n}' > D/wf_legs.jsonl
```

**Flag cells (`wf_flag_cells.jsonl`).** `gap` = flagged hit rate minus mean rating with a season-week clustered SE; `strat` = flagged minus unflagged hit rate inside season x rating band (0.90, 0.92, 0.94, 0.96+), weighted by n1 n0 / (n1 + n0), binomial SE; `haircut` = for test seasons 2024 to 2026 the flagged cell gap over earlier test seasons, divided by (legs + 100), added to the rating, with the paired Brier change clustered by season-week.

```
jq -s -c 'def sm(f): map(f) | add // 0; def st: if length == 0 then null else {n: length, hit: (sm(.y) / length), p: (sm(.p) / length), brier: ((map((.p - .y) * (.p - .y)) | add) / length)} end; def cl(f): length as $N | if $N == 0 then null else (sm(f) / $N) as $g | (group_by(.wk) | map(sm(f) - $g * length) | map(. * .) | add | sqrt) as $s | {g: $g, se: ($s / $N)} end; . as $LEGS | ($LEGS | group_by(.c)[]) as $C | ("deep", "shallow", "part", "lowrel", "hiyac") as $fn | ($C | map(select(.f[$fn] == true))) as $F | ($C | map(select(.f[$fn] == false))) as $U | {class: $C[0].c, flag: $fn, flagged: ($F | st), unflagged: ($U | st), gap: ($F | cl(.y - .p)), ugap: ($U | cl(.y - .p)), by_season: [$F | group_by(.s)[] | [.[0].s, length, (sm(.y) / length), (sm(.p) / length)]], strat: ([($C | map(select(.f[$fn] != null)) | group_by([.s, .b])[]) | map(select(.f[$fn])) as $a | map(select(.f[$fn] | not)) as $b | select(($a | length) > 0 and ($b | length) > 0) | (($a | length) * ($b | length) / length) as $w | (($a | sm(.y)) / ($a | length)) as $h1 | (($b | sm(.y)) / ($b | length)) as $h0 | {w: $w, d: ($h1 - $h0), dp: ((($a | sm(.p)) / ($a | length)) - (($b | sm(.p)) / ($b | length))), v: ($w * $w * ($h1 * (1 - $h1) / ($a | length) + $h0 * (1 - $h0) / ($b | length)))}] | sm(.w) as $W | if $W > 0 then {gap: (sm(.w * .d) / $W), pgap: (sm(.w * .dp) / $W), se: ((sm(.v) | sqrt) / $W), strata: length} else null end), haircut: ([(2024, 2025, 2026) as $S | ($F | map(select(.s < $S))) as $pr | (if ($pr | length) > 0 then ((($pr | sm(.y)) - ($pr | sm(.p))) / (($pr | length) + 100)) else 0 end) as $sh | $F[] | select(.s == $S) | . + {p1: ([([(.p + $sh), 0.01] | max), 0.999] | min), sh: $sh}] | if length == 0 then null else . as $h | ($h | cl((.p - .y) * (.p - .y) - (.p1 - .y) * (.p1 - .y))) as $g | {n: length, hit: (sm(.y) / length), p: (sm(.p) / length), p_adj: (sm(.p1) / length), b0: ((map((.p - .y) * (.p - .y)) | add) / length), b1: ((map((.p1 - .y) * (.p1 - .y)) | add) / length), gain_e4: ($g.g * 10000), t: (if $g.se > 0 then ($g.g / $g.se) else null end), shifts: ($h | group_by(.s) | map([.[0].s, .[0].sh]))} end)}' D/wf_legs.jsonl > D/wf_flag_cells.jsonl
```

**Selection (`wf_selection.jsonl`).** Each season-week: the N highest-rated legs of a class (baseline) against the N highest-rated legs that pass the rule. `wk_diff` is the mean over weeks of (rule hit rate minus baseline hit rate); `wk_se` its standard error over 70 weeks.

```
jq -s -c 'def sm(f): map(f) | add // 0; def mean: add / length; def sim($cls; $N; rule): [.[] | select(.c == $cls)] | group_by(.wk) | map((sort_by([(0 - .p), .pid])) as $a | ($a | .[0:$N]) as $b | ([$a[] | select(rule)] | .[0:$N]) as $r | select(($b | length) > 0 and ($r | length) > 0) | {wk: .[0].wk, s: .[0].s, nb: ($b | length), nr: ($r | length), hb: ($b | sm(.y)), hr: ($r | sm(.y)), pb: ($b | sm(.p)), pr: ($r | sm(.p)), bb: ($b | sm((.p - .y) * (.p - .y))), br: ($r | sm((.p - .y) * (.p - .y))), swapped: ([$b[] | select(rule | not)] | length)}) | . as $W | ($W | map((.hr / .nr) - (.hb / .nb))) as $d | ($d | mean) as $m | {cls: $cls, N: $N, weeks: length, base: {n: sm(.nb), hit: (sm(.hb) / sm(.nb)), p: (sm(.pb) / sm(.nb)), brier: (sm(.bb) / sm(.nb))}, rule: {n: sm(.nr), hit: (sm(.hr) / sm(.nr)), p: (sm(.pr) / sm(.nr)), brier: (sm(.br) / sm(.nr))}, swapped: sm(.swapped), wk_diff: $m, wk_se: ((($d | map((. - $m) * (. - $m)) | add) / (length - 1) | sqrt) / (length | sqrt)), by_season: [group_by(.s)[] | [.[0].s, (sm(.hb) / sm(.nb)), (sm(.hr) / sm(.nr))]]}; (sim("NO_tight_recy"; 8; (.f.deep or .f.part == true) | not)), (sim("NO_tight_recy"; 16; (.f.deep or .f.part == true) | not)), (sim("NO_tight_recy"; 16; .f.deep | not)), (sim("NO_tight_rec"; 16; (.f.part == true) | not)), (sim("NO_tight_recy"; 16; .f.shallow)), (sim("NO_r4_recy"; 16; .f.deep | not)), (sim("NO_r4_recy"; 16; .f.shallow))' D/wf_legs.jsonl > D/wf_selection.jsonl
```

**Miss class (report section 7.6).**

```
jq -s -c 'def mc: if .y == 1 then null elif (.act == null or .act.tgt == 0) then "zero_targets" elif .act.tgt <= 2 then "low_targets" elif .act.tgt < 0.6 * (.T / .n) then "volume_short" elif (.act.ex - .act.rec) >= 1 then "catch_shortfall" else "caught_but_short" end; [.[] | select(.c == "YES_floor_recy" or .c == "YES_floor_rec") | . + {mc: mc}] | group_by(.c)[] | {c: .[0].c, n: length, misses: (map(select(.y == 0)) | length), classes: (map(select(.y == 0)) | group_by(.mc) | map([.[0].mc, length]))}' D/wf_legs.jsonl
```

**Quotes and forward seed.** The three capture files holding `KXNFLRECYDS` / `KXNFLREC` were found with `grep -l -m1`:

```
cat data/raw/weekend_football/20261226T1820/a91fc4f1eb82e8b1a7f020c39614731d3ca319acb571c4357de6d4e755359568.json data/raw/weekend_football/20261226T1820/9814be6db60b96f9678bc6d27d6d503b85eb46e590b7397d9923b9888c843d48.json data/raw/weekend_football/20261226T1820/52020c49cb9e8c0e015a2f799c247b159f5263d2a9f5bc9f09cb77ca5fb65f66.json | jq -c '.fetched_at as $ft | .data.events[]? | .event_ticker as $ev | .markets[]? | {src: "q", ev: $ev, ticker, sub: .yes_sub_title, yb: ((.yes_bid_dollars // "0") | tonumber), ya: ((.yes_ask_dollars // "1") | tonumber), nb: ((.no_bid_dollars // "0") | tonumber), na: ((.no_ask_dollars // "1") | tonumber), status, ft: $ft}' > D/rec_quotes.jsonl
```

The forward-seed join keys a quote to a feed row on the Kalshi team string plus the name key of the quote's `yes_sub_title` before the colon; `tightest_no_rung_090` marks, per player and market, the lowest rung whose NO mid is 0.90 or more.

```
cat D/shadow_nfl11_2026w16.jsonl D/rec_quotes.jsonl | jq -s -c 'def nk: ascii_downcase | gsub("[^a-z]"; "") | sub("(jr|sr|iii|ii|iv)$"; ""); def rd($k): (. * $k | round) / $k; (reduce (.[] | select(.row_type == "player")) as $x ({}; .[$x.kalshi_teams + "|" + $x.player_key] = $x)) as $S | [.[] | select(.src == "q" and .status == "active") | . as $q | ($q.ev | capture("-26DEC(?<dd>[0-9]{2})(?<gm>[A-Z]+)")) as $e | select($e.dd == "27" or $e.dd == "28") | ($q.sub | split(": ")) as $sp | $S[$e.gm + "|" + ($sp[0] | nk)] as $r | {schema_version: "cla227.nfl11.fwd.v1", ticker: $q.ticker, series: ($q.ticker | split("-")[0]), market: (if ($q.ticker | startswith("KXNFLRECYDS")) then "rec_yards" else "receptions" end), threshold: ($q.ticker | split("-")[-1] | tonumber), kalshi_teams: $e.gm, quote_name: $sp[0], matched: ($r != null), game_id: ($r.game_id // null), kickoff_utc: ($r.kickoff_utc // null), player_id: ($r.player_id // null), position: ($r.position // null), feed_status: ($r.status // null), yes_bid: $q.yb, yes_ask: $q.ya, no_bid: $q.nb, no_ask: $q.na, mid_no: ((1 - ($q.yb + $q.ya) / 2) | rd(10000)), width: (($q.ya - $q.yb) | rd(10000)), quote_fetched_at: $q.ft, flags: ($r.flags // null), depth_role: ($r.role.depth_role // null), snap_role: ($r.role.snap_role // null), notes: (if $r == null then null elif ($q.ticker | startswith("KXNFLRECYDS")) then $r.notes_by_leg["NO|rec_yards|ge0.90"] else $r.notes_by_leg["NO|receptions|ge0.90"] end), side_logged: "NO", promoted: false, stake_usd: 0, result: null}] | group_by(.kalshi_teams + "|" + .quote_name + "|" + .market) | map((map(select(.mid_no >= 0.90)) | map(.threshold) | min) as $t | map(. + {tightest_no_rung_090: ($t != null and .threshold == $t)})) | add | .[]' > D/forward_seed_2026w16.jsonl
```

**Placed legs.** `cat D/thresholds_wf.jsonl D/stage_b_asof.jsonl research/claude_architect/reports/CLA-133_scripts/real_legs.jsonl | jq -s` keyed on name key + week against `hist` rows of 2026; 40 of the 137 rows carry no player name in that extract and 97 join.

## Golden values (all from the executed jq run)

- Stage A: 35,593 rows; `cmp` against `CLA-137_scripts/rp.jsonl` is silent.
- Stage B against `CLA-137_scripts/jr.jsonl` (`recy` rows): curves equal; 9,332 of 9,366 rows matched on player + game (the other 34 are player-games with no target, which have no `hist` row); 9,277 usable in both; largest absolute difference in `croe`, `qcroe`, `yacoe`, `adot` is 0; `snsh` equal on 9,270, different on 1, null on one side on 6.
- Re-running the final `stage_b_asof.jq` on the full data reproduced `stage_b_asof.jsonl` byte for byte.
- Fixture: stage B on `tests/fixture_rp.jsonl` + `fixture_sn.jsonl` with `curves_frozen.json` equals the full-data rows for 17 players and 2 teams (19 of 19); stage C on the fixture equals `tests/expected_shadow_TB_ATL.jsonl` byte for byte after dropping `generated_at_utc`.
- 2026 cuts: WR `adot` 12.028 / 9.44, `snsh` 0.502, `crel` -0.07, `yacoe` 0.21; TE 7.415 / 5.82, 0.474, -0.048, 0.25.
- `wf_legs.jsonl`: `YES_floor_recy` 1,626 legs (hit 0.9397, rated 0.9415); `YES_floor_rec` 1,665; `NO_tight_recy` 6,834 (0.9368, 0.9397).
- Deep role on `NO_tight_recy`: 2,454 legs, 0.926 against 0.940. Part-time on `NO_tight_rec`: 703 legs, 0.915 against 0.935.
- Miss classes on 0.90+ floors: 15+ yards 2 / 23 / 37 / 32 / 4 of 98; 2+ receptions 1 / 31 / 47 / 22 / 0 of 101 (same as the CLA-137 table).
- Feed: 188 rows; statuses OK 118, THIN_WINDOW 43, NO_HISTORY 17; flags DEEP_ROLE 45, SHALLOW_ROLE 44, PART_TIME 27, LOW_REL_CATCH 22, HIGH_YAC_PROFILE 47; 4 of 10 games carry `SF21_LOW_CATCH_EFF`; no row fails the as-of check.
- Ticker player code (Kalshi team + first initial + surname letters, suffix dropped) equals the ticker segment for 79 of 79 quoted WR/TE.

## Traps

- `player_key` here drops the generational suffix (`chrisgodwin`); the CLA-223 feed keeps it (`chrisgodwinjr`). Join the two feeds on `player_id`.
- The part-time cut is the 10th percentile of the leg universe, not of rosters: 27 of 118 usable roster rows carry `PART_TIME`.
- Vendor drop rates in the `charted` block are season totals on small counts (one receiver shows 33.3%). Display only.
- The quote capture is 24 to 55 hours before kickoff and only 11 of 76 tightest NO yardage rungs were narrower than 5 cents; re-quote near kickoff before logging a forward leg.
- The capture holds no `*PROT` receiving series, so YES floors on this slate could not be seeded.
- `stage_b_asof.jsonl` `hist` rows exist only for games with a target. A leg on a player who then drew no target has no `hist` row; use a `slate` row for the pre-game view.
- A program that prints a table with `r(k)` rounding fails on cells with no flagged legs (`part` on YES floors is empty in all four classes).
