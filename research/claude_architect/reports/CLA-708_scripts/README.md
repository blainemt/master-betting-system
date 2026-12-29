# CLA-708 scripts: follow-through pass 2 on CLA-674 (CLA-650 "Not found")

Claude Architect worker 2, 2026-12-28 07:48–08:30 PT. Supports `../cla-708_implementation_prototype_follow_through_on_report_cla_674_li.md`.

- No SQLite database, `-wal`/`-shm` file, network call, order or RFQ was touched. No production file was edited.
- Outcomes come only from `../CLA-650_scripts/j650.jsonl` (placed legs, games Dec 3–26). The Dec 26 – Dec 28 pool
  snapshots in `data/prewarm_pool/pool_2026*.json` were read for **decision-time metadata only**; no Dec 27+ result was opened.
- Everything that produced a number ran as an inline one-line `jq` program (python3 needed approval in this runner).
- `cla708_found_live_v3.py` and `test_cla708_found_live_v3.py` were **not executed** here. The parity test compares the
  port with `fixture_expected.jsonl`, which the jq stage produced. Run `python3 -m unittest test_cla708_found_live_v3 -v`
  from this folder before relying on the port.

## Files

| File | Rows | What |
|---|---:|---|
| `j708n.jsonl` | 5,725 | Placed NBA prop legs (j650, priced, with placement time) joined to CLA-646 ESPN Out/Doubtful events: teammate news age `tmA`, count `tmN`, knowable `tmK`, absorbed `tmAbs` (last tracker quote at or after the news), new vs relist `tmNew`, opponent news `opA`, own-player events before (`ownPre`) and after (`ownPost`) placement |
| `pools_news.jsonl` | 88 | Every saved pool snapshot (`generated_pt` + `legs`), NBA prop legs enriched with leak-free news fields (`teammate_news_age_min`, `news_age_min`, `news_own_downgrade`, `news_src`) |
| `stage_v3.jq` | – | The v3 gate stage, exactly as run (one line; paste inline, `jq -f` is refused) |
| `shadow_v3_pools.jsonl` | 73,731 | v3 shadow rows: 24,577 pool legs × delays 0/15/30 min |
| `fixture_keys.json` | 62 | One (pool, ticker, side) per decision signature at delay 15 |
| `fixture_pools.jsonl` | 17 pools / 62 legs | Fixture input built from `pools_news.jsonl` |
| `fixture_expected.jsonl` | 186 | jq-stage output on the fixture (the parity target) |
| `cla708_found_live_v3.py` | – | Python port: `evaluate_leg`, `evaluate_pool`, `enrich_pool_with_news`, consumers `parlay_builder_view`, `replacement_candidates`, `dabble16`, `ticket_check`; CLI `--pool --events --delays --out` |
| `test_cla708_found_live_v3.py` | 25 tests | parity + rule + consumer tests |
| `multiple_testing_ledger.jsonl` | 52 tests | 6 families, 0 promotions |

## Programs (as run; `R` = `/workspace/master-betting/research/claude_architect/reports`, full paths were used)

### 1. Placed-leg news join → `j708n.jsonl`

```
cat R/CLA-646_scripts/nba_out_events.jsonl R/CLA-650_scripts/j650.jsonl | jq -n -c 'def tz: if (.|length) > 19 and (.[19:20]=="-" or .[19:20]=="+") then ((.[20:22]|tonumber)*3600) * (if .[19:20]=="-" then 1 else -1 end) else 0 end; reduce inputs as $r ({E:{},L:[]}; if $r.snap then .E[$r.team] += [$r] elif ($r.sport=="nba" and $r.p2!=null and (($r.ts // "")|length) > 18 and ($r.cls|test("PROP|PROT"))) then .L += [$r] else . end) | .E as $E | .L[] | (.tk|split("-")) as $p | ($p[2][0:3]) as $tm | ($p[1]) as $tok | ($tok[7:10]) as $t1 | ($tok[10:13]) as $t2 | (if $tm==$t1 then $t2 else $t1 end) as $opp | ($p[2][3:]|sub("[0-9]+$";"")) as $self | ((.ts[0:10]+"T"+.ts[11:19]+"Z"|fromdateiso8601) + (.ts|tz)) as $T | (if .lead!=null then $T + .lead*60 else null end) as $tip | (if .age!=null then $T - .age*60 else null end) as $qt | [($E[$tm] // [])[] | . as $x | select($x.e <= $T and $x.e >= ($T-86400) and $x.run_end >= ($T-21600) and (($self|startswith($x.key))|not))] as $tev | [($E[$tm] // [])[] | . as $x | select($self|startswith($x.key))] as $own | [($E[$opp] // [])[] | . as $x | select($x.e <= $T and $x.e >= ($T-86400) and $x.run_end >= ($T-21600))] as $oev | (if ($tev|length)>0 then ($tev|max_by(.e)) else null end) as $nw | ([$own[] | select(.e <= $T and .e >= ($T-86400) and .run_end >= ($T-21600))] | if length>0 then max_by(.e) else null end) as $op | ([$own[] | select(.e > $T and .e <= ($T+43200))] | if length>0 then min_by(.e) else null end) as $oa | {ticket, tag, d, game, tk, sd, cls, y, p2, lead, tsraw:.ts, T:$T, tip:$tip, nq, age, qt:$qt, tm:$tm, self:$self, tmN:($tev|length), tmA:(if $nw then (($T-$nw.e)/60|round) else null end), tmK:(if $nw then ($nw.snap <= $T) else null end), tmAbs:(if ($nw and $qt!=null) then ($qt >= $nw.e) else null end), tmNew:(if $nw then ($nw.first_row or (($nw.prev_tier=="OUT" or $nw.prev_tier=="DOUBTFUL")|not)) else null end), opN:($oev|length), opA:(if ($oev|length)>0 then (($T-($oev|map(.e)|max))/60|round) else null end), ownPre:(if $op then (($T-$op.e)/60|round) else null end), ownPost:(if $oa then (($oa.e-$T)/60|round) else null end), ownPostTip:(if ($oa and $tip!=null) then ($oa.e <= $tip) else null end)}' > R/CLA-708_scripts/j708n.jsonl
```

Placement-time trap: j650 `ts` comes in two layouts (`2026-12-21T12:00:45-08:00` and `2026-12-25 16:50:59…`); the
`tz` helper reads the offset when present. All 5,725 kept rows carry an offset.

### 2. Cell helper (game-clustered residual against `p2`)

```
def st: (length) as $n | (map(.y-.p2)|add/$n) as $m | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mp:((map(.p2)|add/$n)*1000|round/10), r:($m*1000|round/10), se:((group_by(.game)|map((map(.y-.p2)|add) - (length*$m))|map(.*.)|add|sqrt/$n)*1000|round/10), bri:((map((.y-.p2)*(.y-.p2))|add/$n)*10000|round/10000)};
```

Buckets: `nb = none | a_0_20 | b_20_60 | c_60_240 | d_gt240` on `tmA`. Passes: all prices; `p2` in 85–97¢; band × side;
`tmAbs` within 240 min; YES by class × news; NO by news; YES `tmNew`; contract level (`group_by(.tk)|map(min_by(.T))`);
stratified within `d|cls` (weight n1·n0/(n1+n0), binomial variance; not clustered, so read the contract-level cell).

### 3. PROT drill and walk-forward

Drill: `map(select(.p2>=0.85 and .p2<=0.97 and .cls=="PROT_FLOOR_YES"))`, then splits by `[news, p2>=0.96]`, contract level,
news age (60/240/720/1440), `tmN>1`, by date, leave-one-game-out, top games.

Walk-forward (contract level, prior dates only):
```
jq -s -c 'def clip: if . < 0.01 then 0.01 elif . > 0.995 then 0.995 else . end; map(select(.p2>=0.85 and .p2<=0.97 and .cls=="PROT_FLOOR_YES")) | group_by(.tk) | map(min_by(.T)) | map(. + {nw:(.tmN>0)}) as $A | ($A|map(.d)|unique) as $D | [ $D[1:][] as $d | ($A|map(select(.d < $d and .nw))) as $tr | ($tr|length) as $nt | (if $nt>0 then ($tr|map(.y-.p2)|add) else 0 end / ($nt+50)) as $off | $A[] | select(.d==$d and .nw) | {game, d, y, p:.p2, q:((.p2+$off)|clip), off:$off} ] | (length) as $n | (map((.y-.p)*(.y-.p) - (.y-.q)*(.y-.q))) as $g | ($g|add/$n) as $m | {n:$n, games:(map(.game)|unique|length), bp:..., bq:..., dB:($m*100000|round/100000), se:((group_by(.game)|map((map((.y-.p)*(.y-.p) - (.y-.q)*(.y-.q))|add) - (length*$m))|map(.*.)|add|sqrt/$n)), offs:(map(.off*1000|round/1000)|unique)}' R/CLA-708_scripts/j708n.jsonl
```

### 4. Pool news enrichment → `pools_news.jsonl`

```
cat R/CLA-646_scripts/nba_out_events.jsonl data/prewarm_pool/pool_2026*.json | jq -c -n 'def tsu: <as in stage_v3.jq>; reduce inputs as $r ({E:{},P:[]}; if $r.snap then .E[$r.team] += [$r] elif $r.legs then .P += [{generated_pt:$r.generated_pt, legs:$r.legs}] else . end) | .E as $E | .P[] | (.generated_pt|tsu) as $G | .legs |= map(if (.sport=="NBA" and ((.leg_type // "")|test("prot|prop"))) then ((.ticker|split("-")) as $p | ($p[2][0:3]) as $tm | ($p[2][3:]|sub("[0-9]+$";"")) as $self | [($E[$tm] // [])[] | . as $x | select($x.e < ($G+1) and $x.snap < ($G+1) and $x.e > ($G-86401) and $x.run_end > ($G-21601))] as $ev | [$ev[] | . as $x | select(($self|startswith($x.key))|not)] as $tev | [$ev[] | . as $x | select($self|startswith($x.key))] as $own | . + {teammate_news_age_min:(if ($tev|length) > 0 then ((($G - ($tev|map(.e)|max))/60)|round) else null end), teammate_news_n:($tev|length), news_age_min:(if ($ev|length) > 0 then ((($G - ($ev|map(.e)|max))/60)|round) else null end), news_own_downgrade:(($own|length) > 0), news_src:"espn_labels_cla646"}) else . end)' > R/CLA-708_scripts/pools_news.jsonl
```

Leak-free rule: an event counts only if both its public time `e` and our snapshot time `snap` are at or before the pool build.

### 5. Stage → `shadow_v3_pools.jsonl` and `fixture_expected.jsonl`

`jq -c '<stage_v3.jq body>' R/CLA-708_scripts/pools_news.jsonl > R/CLA-708_scripts/shadow_v3_pools.jsonl`, and the same
body on `fixture_pools.jsonl` → `fixture_expected.jsonl`.

### 6. Aggregations on `shadow_v3_pools.jsonl`

- by delay: `group_by(.delay_min)` → decision counts, `PH_phase_flip_since_build` counts by sport, live counts;
- reasons at delay 15 and delay 0: `map(.blocks+.replace_reasons+.requote_reasons+.notes)|flatten|group_by(.)`;
- in-band rates (delay 0, mid 85–97¢, NCAAB excluded) by `sport|phase_place`;
- Kalshi-occurrence legs: `select(.start_source=="kalshi_occurrence_minus3h")` by phase, mid, class, decision;
- NBA PROT news coverage: `teammate_age_min != null`, `any_age_min < 20.01`, `own_listed_out`.

### 7. ESPN feed cadence (nba_out_events.jsonl)

Distinct `snap` gaps (median, p10, p90) and detection lag `snap − e` for the 309 events with an ESPN note time.

## Check values

- j708n: 5,725 legs, 93 games; news ≤ 20 min 38 legs (6 games); own-player event before placement 0.
- shadow at delay 0: BLOCK 919, REPLACE 1,527, REQUOTE 141, PASS 21,990; phase flips 29 (delay 0), 568 (15), 1,135 (30).
- fixture: 186 rows; BLOCK 76, REPLACE 22, REQUOTE 57, PASS 31 (after the GSU rule was added; 15 rule codes).
- GSU at delay 0: 122 rows (29 Kalshi-occurrence + 93 null-source), matching CLA-704's 122 false-pregame rows.
