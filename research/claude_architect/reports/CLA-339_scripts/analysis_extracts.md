# CLA-339 extraction one-liners and small passes

Saved by the main thread on 2026-12-27. Each body ran inline as `jq '<body>'` (single line). `S` = this folder, `R` = `research/claude_architect/reports`. The longer passes are in `pass_*.jq`.

## E1. DraftKings closes from ESPN NHL summaries → `espn_ml.jsonl` (317 rows)

`cat data/raw/grading/espn_nhl_40189*.json | jq -c '<body>' > S/espn_ml.jsonl`

```
{eid: .header.id, hml: .pickcenter[0].homeTeamOdds.moneyLine, aml: .pickcenter[0].awayTeamOdds.moneyLine, ou: .pickcenter[0].overUnder, hop: .pickcenter[0].moneyline.home.open.odds, aop: .pickcenter[0].moneyline.away.open.odds, prov: .pickcenter[0].provider.name, st: .header.competitions[0].status.type.name}
```

Check: 317 rows, all DraftKings, all final, all with moneyline and total (5.5 on 90 games, 6.5 on 227). Mean no-vig home probability 0.536, home win rate 0.511, mean hold 4.3%.

## E2. As-of game rows → `g_rows.jsonl` (611 rows)

`grep '"k":"g"' R/CLA-244_scripts/stage_b_asof.jsonl > S/g_rows.jsonl`

## E3. NHL game legs on placed tickets → `tk_nhl_game_legs.jsonl` (290 rows)

`grep -h 'KXNHL' data/real_kalshi_combos.jsonl | jq -c '<body>' > S/tk_nhl_game_legs.jsonl`

```
select((.legs | type) == "array") | . as $t | .legs[] | select((.ticker // "") | test("^KXNHL(SPREAD|TEAMTOTAL|TOTAL|GAME)-")) | {tag: $t.tag, sd: $t.slate_date, ts: $t.ts_pt, stake: ($t.stake // $t.requested_stake // null), tm: $t.target_multiple, nl: ($t.legs | length), t: .ticker, side: (.side // "yes"), ask: (.side_ask // .ask // null), bid: (.side_bid // null), title: (.title // null), phase: (.phase // null), start: (.start_utc // null), sharp: (.sharp_p // null)}
```

Rows by slate: 37 with no slate date (one ticket), Dec 8: 31, Dec 11: 35, Dec 16: 25, Dec 17: 28, Dec 18: 8, Dec 21: 31, Dec 22: 13, Dec 26: 39, Dec 27: 43. `phase` is null on 240 rows.

## E4. NHL game legs in the autopsy table → `la_nhl_game_legs.jsonl` (169 rows, 90 unique)

`grep -h '"sport": *"nhl"' research/loss_autopsy/legs_all.jsonl | jq -c '<body>' > S/la_nhl_game_legs.jsonl`

```
select(.market == "KXNHLSPREAD" or .market == "KXNHLTOTAL" or .market == "KXNHLGAME" or .market == "KXNHLTEAMTOTAL") | {tag, combo, sd: .slate_date, t: .ticker, side, ask, result, final, won: .ticket_won, nm: .ticket_n_missed, nl: .ticket_n_legs}
```

Not used in the report's tables (the ticket file E3 covers the same dates plus Dec 26).

## E5. Today's tickets, slim → `tickets_2026-12-27.jsonl` (28 rows)

`grep -h '"slate_date": *"2026-12-27"' data/real_kalshi_combos.jsonl | jq -c '<body>' > S/tickets_2026-12-27.jsonl`

```
select((.legs | type) == "array") | {tag, ts: .ts_pt, stake: (.stake // .requested_stake // null), tm: .target_multiple, legs: (.legs | map({ticker, side: (.side // "yes"), ask: (.side_ask // null), bid: (.side_bid // null), prot: (.protected // false), start: (.start_utc // null)}))}
```

Check: 28 tickets, 28 distinct tags, $80.88 total stake, 2,085 legs, 18 tickets with NHL legs, 43 NHL leg instances, placed 12:21 PM to 2:44 PM PT. Only pre-bet fields are kept; no outcome field is read.

## E6. Today's game rows → `nhl06_games_2026-12-27.jsonl` (7 rows)

`grep -h '"row_type":"game"' R/CLA-244_scripts/shadow_nhl06_2026-12-27.jsonl > S/nhl06_games_2026-12-27.jsonl`

## E7. Four-season raw rows → `raw_a.jsonl` (3,935 rows), `raw_b.jsonl` (611 rows)

`jq -R -s -c '<body A>' research/context/ref_history/nhl_games_refs_asof.csv > S/raw_a.jsonl`

```
split("\n") | .[1:] | map(select(length > 0) | split(",")) | map(select((.[10] | length) > 0 and (.[8] | length) == 10 and (.[2] | length) > 0 and (.[12] | length) > 0 and (.[0][0:4] != "2026")) | {gid: .[0], d: .[8], s: (.[0][0:4]), h: .[10], a: .[11], hg: (.[12] | tonumber), ag: (.[13] | tonumber), ch_h: (.[3] | tonumber), ch_a: (.[2] | tonumber)}) | .[]
```

`jq -c '<body B>' S/g_rows.jsonl > S/raw_b.jsonl`

```
{gid: (.gid | tostring), d, s: "2026", h, a, hg, ag, ch_h: .R.ppo_h, ch_a: .R.ppo_a}
```

CSV columns used: 0 `gid`, 2 `pp_opp_a`, 3 `pp_opp_h`, 8 `date`, 10 `home_team`, 11 `away_team`, 12 `gf` (home goals), 13 `ga` (away goals). The CSV's own 2026-27 rows are dated only to Oct 20 (148 games), so 2026-27 comes from `g_rows.jsonl`.

## P3b. Pair gaps on three earlier seasons → `res_P3b_pair_dependence_3seasons.json`

`jq -s -c '<body>' S/raw_a.jsonl`

```
def b($c): if $c then 1 else 0 end; def gap($R; fa; fb): ($R | map({a: fa, b: fb})) as $P | ($P | length) as $n | (($P | map(.a) | add)/$n) as $pa | (($P | map(.b) | add)/$n) as $pb | (($P | map(.a*.b) | add)/$n) as $j | (($j - $pa*$pb)*1000 | round / 10); def tab($T): {n: ($T | length), tt2_both: gap($T; .t.tt2; .o.tt2), tt2_under95: gap($T; .t.tt2; .u95), tt2_opp_no3: gap($T; .t.tt2; .o.no3), tt2_own_no3: gap($T; .t.tt2; .t.no3), no3_both: gap($T; .t.no3; .o.no3), no3_under95: gap($T; .t.no3; .u95), le5_under95: gap($T; .t.le5; .u95), tt2_own_le5: gap($T; .t.tt2; .t.le5), tt2_opp_le5: gap($T; .t.tt2; .o.le5), win_tt2: gap($T; .t.win; .t.tt2), rates: {tt2: (($T | map(.t.tt2) | add)/($T | length) * 1000 | round / 10), no3: (($T | map(.t.no3) | add)/($T | length) * 1000 | round / 10), le5: (($T | map(.t.le5) | add)/($T | length) * 1000 | round / 10), u95: (($T | map(.u95) | add)/($T | length) * 1000 | round / 10)}}; [.[] | {s, u95: b(.hg+.ag <= 9), t: {tt2: b(.hg >= 2), le5: b(.hg <= 5), no3: b(.hg-.ag < 3), win: b(.hg > .ag)}, o: {tt2: b(.ag >= 2), le5: b(.ag <= 5), no3: b(.ag-.hg < 3), win: b(.ag > .hg)}} | ., (. + {t: .o, o: .t})] | {all3: tab(.), by_season: (group_by(.s) | map({s: .[0].s} + tab(.)))}
```

## P5. Realised chances by pre-game flag (report section 3.2); output printed, not saved

`jq -s -c '<body>' S/g4.jsonl`

```
def fx($v; $lo; $hi): if $v <= $lo then "1LOW" elif $v >= $hi then "3HIGH" else "2MID" end; map(select(.nh >= 10 and .na >= 10)) | [.[] | {xi: (.xo_h/.lo), xk: (.xo_a/.lo), ch: .ch_h, och: .ch_a, gf: .hg, lo}, {xi: (.xo_a/.lo), xk: (.xo_h/.lo), ch: .ch_a, och: .ch_h, gf: .ag, lo}] | {n: length, by_xi: (group_by(fx(.xi; 0.92; 1.08)) | map({fl: fx(.[0].xi; 0.92; 1.08), n: length, mean_xi: ((map(.xi) | add)/length), real_ch: ((map(.ch) | add)/length), goals: ((map(.gf) | add)/length)})), by_xe: (group_by(fx(.xi-.xk; 0-0.15; 0.15)) | map({fl: fx(.[0].xi-.[0].xk; 0-0.15; 0.15), n: length, real_edge: ((map(.ch-.och) | add)/length)})), by_ch: (group_by(if .ch <= 2 then 0 elif .ch == 3 then 1 else 2 end) | map({k: (if .[0].ch <= 2 then "0to2" elif .[0].ch == 3 then "3" else "4plus" end), n: length, mean_ch: ((map(.ch) | add)/length), tt2: ((map(if .gf >= 2 then 1 else 0 end) | add)/length), le4: ((map(if .gf <= 4 then 1 else 0 end) | add)/length), goals: ((map(.gf) | add)/length)}))}
```

Values used: 7,750 team-games. Flag LOW 1,862 rows, realised chances 2.593, goals 2.977; MID 4,054, 2.815, 3.106; HIGH 1,834, 3.016, 3.186. Edge flags 1,019 rows each, realised chance edge −0.245 / +0.245. By realised chances: 0–2 (3,448 rows, mean 1.567) team over 1.5 at 79.3%, team over 4.5 NO at 81.8%, goals 2.973; 3 (2,137) 79.6%, 79.9%, 3.056; 4+ (2,165, mean 4.599) 83.9%, 74.5%, 3.324.

## Today's ticket summary (report sections 3.1, 5.2); output printed, not saved

`jq -s -c '<body>' S/tk_nhl_game_legs.jsonl`

```
map(select(.sd == "2026-12-27")) | {by_leg: (group_by(.t + ":" + .side) | map({leg: (.[0].t + ":" + .[0].side), tickets: length, dollars: ((map(.stake // 0) | add) * 100 | round / 100), ask_min: (map(.ask) | min), ask_max: (map(.ask) | max), phase: (map(.phase) | unique)})), by_game: (group_by(.t | split("-") | .[1]) | map({game: (.[0].t | split("-") | .[1]), tickets: (map(.tag) | unique | length), dollars: ((group_by(.tag) | map(.[0].stake // 0) | add) * 100 | round / 100)})), total_tickets: (map(.tag) | unique | length), total_dollars: ((group_by(.tag) | map(.[0].stake // 0) | add) * 100 | round / 100)}
```

The same numbers are in the leg and game-exposure rows of `shadow_cla339_2026-12-27.jsonl`.
