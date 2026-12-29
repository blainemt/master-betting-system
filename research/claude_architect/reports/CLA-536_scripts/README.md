# CLA-536 scripts: CSW cross-sport transfer

Executed in the Claude Architect parallel runner, Dec 28, 2026, between 01:16 and 01:45 PT. Python and DuckDB are refused in this runner, so every number in the report comes from the inline `jq` programs below, run as one-liners. Paths are relative to `/workspace/master-betting`; the commands themselves used absolute paths. No outcome dated Dec 27, 2026 or later is used:
- NFL 2026 week 16 is dropped.
- NHL rows need `d < "2026-12-27"`.
- NCAAB rows need a UTC tip before `"2026-12-27"`.
- The NBA extracts end Dec 25.

## 1. NFL QB-week extract

`nfl_qb_weeks.jsonl` has 4,240 rows.

```
grep -h ",QB," data/raw/nfl_week_2020.csv … data/raw/nfl_week_2025.csv data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv | jq -R -c 'gsub("\"[^\"]*\"";"") | split(",") | select(.[3]=="QB") | {pid:.[0], s:(.[6]|tonumber), w:(.[7]|tonumber), st:.[8], g:.[9], tm:.[10], op:.[11], cmp:(.[12]|tonumber? // 0), att:(.[13]|tonumber? // 0), yds:(.[14]|tonumber? // 0), int:(.[16]|tonumber? // 0), sk:(.[17]|tonumber? // 0)} | select(.st=="REG" and (.att + .sk) > 0)'
```

## 2. As-of QB and defence sums

`nfl_qb_asof.jsonl` has 4,232 rows, with 2026 week 16 removed. Each row gets the sums from earlier weeks only: they are emitted before the row's own values are added.

```
jq -s -c '. as $r | ($r | map(select(.s<2026 or .w<=15))) as $d | ($d | group_by([.s,.op,.w]) | map({k:"\(.[0].s)|\(.[0].op)|\(.[0].w)", s:.[0].s, op:.[0].op, w:.[0].w, sk:(map(.sk)|add), db:(map(.att+.sk)|add), yds:(map(.yds)|add), att:(map(.att)|add), cmp:(map(.cmp)|add)})) as $dw | ($dw | group_by([.s,.op]) | map(sort_by(.w) | reduce .[] as $x ({c:{sk:0,db:0,n:0,yds:0,att:0,cmp:0}, out:[]}; .out += [{k:$x.k, dsk:.c.sk, ddb:.c.db, dn:.c.n, dyds:.c.yds, datt:.c.att, dcmp:.c.cmp}] | .c.sk += $x.sk | .c.db += $x.db | .c.n += 1 | .c.yds += $x.yds | .c.att += $x.att | .c.cmp += $x.cmp) | .out) | flatten | map({key:.k, value:(del(.k))}) | from_entries) as $DA | $d | group_by([.s,.pid]) | map(sort_by(.w) | reduce .[] as $x ({c:{sk:0,db:0,yds:0,att:0,n:0,int:0,cmp:0}, out:[]}; .out += [$x + {qsk:.c.sk, qdb:.c.db, qyds:.c.yds, qatt:.c.att, qn:.c.n, qint:.c.int, qcmp:.c.cmp}] | .c.sk += $x.sk | .c.db += ($x.att+$x.sk) | .c.yds += $x.yds | .c.att += $x.att | .c.n += 1 | .c.int += $x.int | .c.cmp += $x.cmp) | .out) | flatten | map(. + ($DA["\(.s)|\(.op)|\(.w)"] // {dsk:0,ddb:0,dn:0,dyds:0,datt:0,dcmp:0})) | .[]' nfl_qb_weeks.jsonl
```

## 3. Shrunk features and baseline

`nfl_qb_feat.jsonl` has 2,586 rows. The league constants are fitted on 2020–2023 only.

```
jq -s -c 'map(select(.qn>=3 and .dn>=3 and (.qdb/.qn)>=25)) | . as $a | ($a|map(select(.s<=2023))) as $tr | (($tr|map(.sk)|add)/($tr|map(.att+.sk)|add)) as $Lsk | (($tr|map(.yds)|add)/($tr|map(.att+.sk)|add)) as $Lypd | (($tr|map(.att-.cmp)|add)/($tr|map(.att)|add)) as $Linc | $a | map((.att+.sk) as $db | ((.qyds + $Lypd*150)/(.qdb+150)) as $qy | ((.dyds + $Lypd*200)/(.ddb+200)) as $dy | {s, w, pid, tm, op, g, yds, db:$db, sk, q_ypd:$qy, q_dbg:(.qdb/.qn), q_sk:((.qsk+$Lsk*200)/(.qdb+200)), d_sk:((.dsk+$Lsk*200)/(.ddb+200)), d_ypd:$dy, d_inc:(((.datt-.dcmp)+$Linc*150)/(.datt+150)), base:($qy*(.qdb/.qn)*($dy/$Lypd)), Lsk:$Lsk, Lypd:$Lypd, Linc:$Linc}) | .[]' nfl_qb_asof.jsonl
```

## 4. Walk-forward floor-leg Brier (report section 4.1)

The constants were hard-coded from the train fit: `mu`, `sd`, `bq = −2.22` and `bd = 2.81`. The rung is the highest value in {150, 175, …, 300} whose baseline probability is at least 0.85. The two arms are `pq` (QB sack-rate tilt) and `pd` (defence sack-rate tilt). The full one-liner is in the session transcript. Its core is:

```
Phi(z) = 0.5*(1+((z/(2|sqrt))|erf));  p0 = Phi((base+mu-(rung-0.5))/sd);  pq = Phi((base+mu+bq*(q_sk-Lsk)*100-(rung-0.5))/sd)
```

## 5. NHL centre extract

`nhl_centre_games.jsonl` comes from `cat data/raw/nhl_box/*.json | jq -c …`. It keeps centre rows only, with `fo = faceoffWinningPctg` and time on ice in minutes. **It includes rows dated 2026-12-27.** Every analysis filters on `d < "2026-12-27"`, `0 < fo < 1` and `toi >= 13`.

## 6. NBA composite

The program reads `cat CLA-502_scripts/nba_legs502.jsonl CLA-521_scripts/nba_legs521b.jsonl | jq -s` and joins the two files on `gid|player|market|thr|side`. It computes `comp = (z(ofdt)+z(odbr))/2` and splits the legs into terciles on the side among legs with mid ≥ 0.85. The walk-forward step fits a per-side, per-tercile shift (hit − mid) on Dec 3–14, adds it to the mid on Dec 15–25, clips to [0.5, 0.995], and compares Brier scores.

SE bug fixed during the run: `(S)|sqrt/length` divides by `S|length`, which for a number is its absolute value. The correct form is `((S)|sqrt) / length`.

## 7. NCAAB stop rate

The program reads `cat CLA-520_scripts/ncaab_tg.jsonl CLA-520_scripts/ncaab_asof.jsonl | jq -s` and works in three steps:
- It sets team-game stop = opponent TOV + own BLK, and opponent possessions = FGA − ORB + TOV + 0.44·FTA.
- It sums those over strictly earlier games for each team, keyed `g|team`.
- It joins the sums to the closing total by `g`, using the team ids from `ncaab_tg`.

Output: `ncaab_stop_games.jsonl`.

## Unexecuted

The Python port in report section 7 has never been run.
