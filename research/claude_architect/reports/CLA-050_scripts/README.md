# CLA-050 helper queries

All measured numbers ([M]) in `cla-050_pff_feed__nfl_ncaaf_grades__routes__coverage___p.md` came from the inline `jq` pipelines below.
Python, DuckDB and `jq --rawfile` were denied in this worker session, so files are joined by `cat a b | jq -R -s` and split on their header lines.
Freebuff should port each query to Python/DuckDB (ticket P50-02) and confirm the numbers before anything is frozen.

Shared definitions (pasted at the top of each program):

```jq
def tables: split("\n") | map(select(length>0))
  | reduce .[] as $l ([]; if ($l|startswith("player,player_id")) then . + [[ $l ]] else (.[-1] += [$l]) end)
  | map((.[0]|split(",")) as $h | .[1:] | map(split(",") as $r | reduce range(0;$h|length) as $i ({}; .[$h[$i]] = $r[$i])));
def num: if .=="" or .==null then null else tonumber end;
```

PFF CSVs contain no quoted fields (`grep -c '"' *.csv` is 0 for all five), so a plain comma split is safe.
`data/raw/nfl_week_*.csv` has a quoted `headshot_url` with an embedded comma; strip it first with `gsub("\"[^\"]*\"";"")`.

## q01 — games per team in the snapshot

```
cat receiving_summary.csv | jq -R -s -r 'split("\n")[1:] | map(select(length>0)|split(","))
  | group_by(.[3]) | map({t:.[0][3], g:(map(.[4]|tonumber)|max)}) | group_by(.g)
  | map("\(.[0].g) games: \(map(.t)|join(" "))") | .[]'
```

## q02 — method-of-moments shrinkage constants

Input: `cat receiving_summary.csv passing_summary.csv offense_blocking.csv pass_rush_summary.csv defense_coverage_summary.csv | jq -R -s -r '…'`

```jq
def mom(x; n; nmin):
  map({x:(x|num), n:(n|num)} | select(.n != null and .x != null and .n >= nmin))
  | (map(.n)|add) as $N | (map(.x)|add) as $X | ($X/$N) as $p | length as $m
  | (map(.n*((.x/.n)-$p)*((.x/.n)-$p))|add) as $ss | (map(.n*.n)|add) as $n2
  | (($ss - ($m-1)*$p*(1-$p)) / ($N - $n2/$N)) as $tau2
  | {m:$m, N:$N, pbar:$p, tau:(if $tau2>0 then ($tau2|sqrt) else 0 end),
     k:(if $tau2>0 then ($p*(1-$p)/$tau2 - 1) else null end)};
def pos(p): map(select(.position==p));
# examples
tables as $T
| ($T[0]|pos("WR")|mom(.targets;.routes;20)),          # TPRR
  ($T[0]|pos("WR")|mom(.receptions;.targets;5)),       # catch rate
  ($T[3]|pos("ED")|mom(.pass_rush_wins;.pass_rush_opp;20)),
  ($T[2]|pos("T")|mom(.pressures_allowed;.snap_counts_pass_block;30)),
  ($T[4]|pos("CB")|mom(.targets;.snap_counts_coverage;30)),
  ($T[1]|pos("QB")|mom(.def_gen_pressures;.dropbacks;30))
```

Minimum-exposure filters used: routes ≥ 20, targets ≥ 5, rush opportunities ≥ 20, pass-block snaps ≥ 30, coverage snaps ≥ 30, dropbacks/attempts/passing snaps ≥ 30, QB pressures ≥ 15.

## q03 — snapshot "through game" reconciliation against nflverse

Input: `cat <crosswalk_players_2026-12-26.csv> <receiving_summary.csv> data/raw/nfl_week_2026.csv | jq -R -s -r '…'`

Logic: split the three tables on their header prefixes (`as_of_date,`, `player,player_id`, `player_id,player_name`); map PFF `player_id` → `canonical_id` (GSIS) through crosswalk rows with `source == "pff"`; sum nflverse `receptions`, `receiving_yards`, `targets` per GSIS id for weeks ≤ 15 and for all weeks present; compare with PFF `receptions`, `yards`, `targets` for `position ∈ {WR, TE, HB}`.

## q04 — route participation and target concentration

Input: `cat receiving_summary.csv passing_summary.csv offense_blocking.csv | jq -R -s -r '…'`

`rp_i = routes_i / (team QB dropbacks × min(player_game_count_i, team_games) / team_games)`, team games = 15 for BUF, CHI, DEN, GB, HST, LA, PHI, SEA and 14 otherwise. ARZ, IND and LV are excluded from the tier table because their `team_name` QB dropback sums are broken by traded quarterbacks (report §2.4).

## q05 — floor base rates and star-out redistribution, 2020–2025

```
cat data/raw/nfl_week_2020.csv … data/raw/nfl_week_2025.csv | grep -E ",(WR|TE),(WR|TE)," | grep ",REG," | jq -R -n -r '
def mean: add/length;
def rate(f): ((map(select(f))|length) / length);
[inputs | gsub("\"[^\"]*\"";"") | split(",")
  | {pid:.[0], pos:.[3], s:(.[6]|tonumber), w:(.[7]|tonumber), team:.[10],
     rec:(.[44]|tonumber), tgt:(.[45]|tonumber), yds:(.[46]|tonumber), td:(.[47]|tonumber)}] as $rows
| ($rows | map("\(.s)|\(.w)|\(.team)") | unique | map({key:., value:true}) | from_entries) as $played
| ($rows | group_by([.s,.pid]) | map(sort_by(.w))) as $ps
# present rows: trailing mean targets over the previous up-to-4 rows, at least 3 prior rows
| [ $ps[] | . as $g | range(3; length) as $i
    | $g[$i] + {t4: ($g[([0,$i-4]|max):$i] | map(.tgt) | mean), gap: ($g[$i].w - $g[$i-1].w)} ] as $pres
# absent stars: trailing mean >= 7.5 after game i, no row in week w (w within 2 weeks), team did play in week w
| [ $ps[] | . as $g | range(2; length) as $i
    | ($g[([0,$i-3]|max):$i+1] | map(.tgt) | mean) as $t4 | select($t4 >= 7.5)
    | (if $i+1 < ($g|length) then $g[$i+1].w else 19 end) as $nx
    | range($g[$i].w+1; ([$nx, $g[$i].w+3]|min)) as $w
    | select($played["\($g[$i].s)|\($w)|\($g[$i].team)"])
    | {k:"\($g[$i].s)|\($w)|\($g[$i].team)", t4:$t4} ] as $abs
| ($pres | group_by("\(.s)|\(.w)|\(.team)")
    | map({key:"\(.[0].s)|\(.[0].w)|\(.[0].team)", value:(map(.t4)|max)}) | from_entries) as $teammax
| ($abs | map(select(.t4 >= ($teammax[.k] // 0))) | map({key:.k, value:.t4}) | from_entries) as $starout
| $pres | map(select(.gap <= 2))
  | map(. + {so: ($starout["\(.s)|\(.w)|\(.team)"] != null)})
  | group_by([.so, (.t4/2|floor)]) | .[]
  | {so:.[0].so, t4_lo:((.[0].t4/2|floor)*2), n:length, t4:(map(.t4)|mean), tgt:(map(.tgt)|mean),
     p_y15:rate(.yds>=15), p_y25:rate(.yds>=25), p_y40:rate(.yds>=40),
     p_r2:rate(.rec>=2), p_r3:rate(.rec>=3), p_r4:rate(.rec>=4), p_td:rate(.td>=1)}'
```

Known limits of q05: a player-week row exists only when the player recorded a statistic, so a healthy player with zero targets is indistinguishable from an absent one; "star out" therefore means "no stat row while the team played". The report bucketed 10+ as one group.
