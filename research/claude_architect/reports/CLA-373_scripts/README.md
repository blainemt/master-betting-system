# CLA-373 scripts (source-status leg rules; shadow only)

Every program below ran inline in jq on 2026-12-27, between 8:35 and 8:45 PM PT. `python3` was refused. No Dec 27 result row was read: the Dec 27 inputs are `combo_fill` rows, pre-bet receipts and ESPN injury snapshots only.

Paths are relative to `/workspace/master-betting`. `S300=research/claude_architect/reports/CLA-300_scripts`.

## Extracts

| file | rows | built by |
|---|---:|---|
| `espn_labels_dec27.jsonl` | 462 | CLA-300 `stage_l1_espn_extract.jq` then `stage_l1b_label.jq` (bodies unchanged) on `grep -h "" data/raw/nba_v2/injuries/2026-12-27_T{0001,1116,1345,1445}.json` |
| `d27_legs.jsonl` | 2,085 | P1 |
| `d27_legs_status.jsonl` | 2,085 | P2 |

## Programs

P1, Dec 27 placed legs (fill rows only):
```
jq -c 'select(.event=="combo_fill" and .slate_date=="2026-12-27") | (.ts_pt//.ts) as $ts | .tag as $tag | .legs[] | {tag:$tag, ts:$ts, tk:.ticker, sp:(.sport|ascii_downcase), sd:.side, prot:.protected, pl:.player, pt:.player_team, pk:.player_key, inj:.injury_status, ask:.side_ask, bid:.side_bid, w:.spread, st:.start_utc, mg:.model_generated, mp:.model_p, cp:(.cal_p//.p_cal), ps:.prob_source, kind:.kind, gk:.game_key}' data/real_kalshi_combos.jsonl > d27_legs.jsonl
```

P2, ESPN tier as of placement. Labels first, then legs; `cat labels legs | jq -c -n`:
```
def nk: ascii_upcase | gsub("[^A-Z ]";"") | split(" ") | map(select(length>0 and . != "JR" and . != "SR" and . != "II" and . != "III" and . != "IV")) | if length == 0 then "" else (.[0][0:1] + (.[1:]|join(""))) end; reduce inputs as $r ({L:{}, S:[], R:[]}; if ($r|has("lab")) then .L[($r.ts|tostring)+"|"+$r.team+$r.key] = $r | .S += [$r.ts] else .R += [$r] end) | (.S|unique) as $S | .L as $L | .R[] | . as $g | (($g.ts[0:19]+"Z")|fromdateiso8601 + 28800) as $pt | (($g.st[0:16]+":00Z")|fromdateiso8601) as $stt | ([$S[]|select(. <= $pt)]|max) as $snap | (if $g.sp=="nba" and $g.pl!=null then ($g.pk|split(":")[2][0:3]) else null end) as $tm | (if $tm!=null then $L[($snap|tostring)+"|"+$tm+($g.pl|nk)] else null end) as $lab | $g + {pt_epoch:$pt, min_to_start:((($stt-$pt)/60)|round), snap_age_min:(if $snap then ((($pt-$snap)/60)|round) else null end), espn_tier:(if $tm==null then null elif $lab==null then "NOT_LISTED" elif $lab.tier=="QUESTIONABLE" then (if $lab.note_t!=null and ($snap-$lab.note_t) < 86400 then "QUESTIONABLE_FRESH" else "QUESTIONABLE_OLD" end) else $lab.tier end), espn_name:($lab.name // null)}
```
Traps:
- Placement stamps are PT (`-08:00`). The program adds 28,800 s after parsing the first 19 characters as UTC.
- Some `start_utc` values lack seconds (`2026-12-27T23:00Z`), so the program parses `[0:16]+":00Z"`.

P3, status class on unique placed legs, game-clustered SE (report 3.1). Input `$S300/shadow_placed_ticket_legs_v4.jsonl`, `jq -s -c`:
```
map(select(.ask_paid!=null)) | group_by(.leg+.slate) | map(.[0] + {gm:(.[0].ticker|split("-")[1])}) | map(. + {fl:(if .status=="RED" then "RED_after_tip" elif .status=="GREEN" then (if (.flags|index("LOOK_STALE_90M")) then "GREEN_look_stale" else "GREEN" end) elif (.flags|index("SPORT_NOT_TRACKED")) then "AMBER_sport_untracked" elif (.flags|index("NO_TRACKER_QUOTE")) then "AMBER_no_tracker_quote" elif (.flags|index("PHASE_TIPPING")) then "AMBER_tipping" else "AMBER_other" end)}) | group_by(.fl) | map(. as $g | ($g|group_by(.gm)|map({r:(map(.result - .ask_paid)|add), n:length})) as $c | ($g|map(.result - .ask_paid)|add/length) as $m | {k:$g[0].fl, n:($g|length), games:($c|length), hit:(($g|map(.result)|add)/($g|length)*1000|round/1000), ask:(($g|map(.ask_paid)|add)/($g|length)*1000|round/1000), d_pp:($m*1000|round/10), se_pp:((($c|map(pow(.r - .n*$m;2))|add)|sqrt)/($g|length)*1000|round/10)})
```
P4, timing bands (report 3.2): the same program with `select(.ask_paid!=null and .min_to_tip!=null)` and the band key `if .min_to_tip < -15 then "a_live_15plus" elif .min_to_tip < 0 then "b_tipping_0_15_after" elif .min_to_tip < 15 then "c_pre_0_15" elif .min_to_tip < 60 then "d_pre_15_60" elif .min_to_tip < 180 then "e_pre_60_180" elif .min_to_tip < 360 then "f_pre_180_360" else "g_pre_360plus" end`.

P5, per-ladder ticket-leg summary (report 3.1, second table): the rung is parsed from `ticket_tag` with `capture("(?<r>[0-9]+)X?$")`. The program keeps rungs 100/250/500/750/1000 and groups by rung. A ticket counts as won when `all(.result==1)`.

P6, tier transitions (report 3.3). Input `$S300/pgx.jsonl`, `jq -s -c`:
```
map(select(.bx_found==true)) | group_by((.e360.tier//"NA")+">"+(.e60.tier//"NA")) | map({k:.[0]|((.e360.tier//"NA")+">"+(.e60.tier//"NA")), n:length, void:(map(select(.bx_played==false))|length)})
```
The same program with `e180` gives the tip − 180 table.

P7, Dec 27 receipts: `cat research/preflight/receipts/2026-12-27/*.json | jq -s -c` then group `[.[].blocks[]|.check+" | "+.detail]` and `[.[].legs[]|.checks|to_entries[]]`.

## Check values

- `d27_legs_status.jsonl`: 2,085 rows. 1,427 NBA player ticket-legs, all `NOT_LISTED`. Snapshot age 0–149 min. Minimum `min_to_start` 4.
- Receipts: 32, all BLOCK. `calibrated_model_p` BLOCK on 2,485 of 2,485 legs.
- Status classes: GREEN 2,713 legs, −0.8 pp (SE 0.8). RED 269 legs, −2.8 pp (SE 1.8).
- Transitions: NOT_LISTED>NOT_LISTED 864 player-games, 4 voids.
