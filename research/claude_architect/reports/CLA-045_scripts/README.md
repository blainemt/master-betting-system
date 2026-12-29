# CLA-045 scripts

## What ran

Every measured number in the report came from inline `jq -s -c '<prelude> <table expression>'` over
`data/raw/cfb/games.jsonl`. Nothing else ran: `python3`, `node` and `bun` were refused.

## Prelude (shared by all tables)

```jq
def num: if type=="string" then (if .=="EVEN" then 100 elif (.=="PK" or .=="Pick") then 0
         else (ltrimstr("+")|tonumber? // null) end) else . end;
def imp: if .<0 then (-.)/((-.)+100) else 100/(.+100) end;
def dec: if .<0 then 1+100/(-.) else 1+./100 end;
def mean: if length==0 then null else add/length end;
def sd: if length<2 then null else (((map(.*.)|mean) - (mean*mean))*length/(length-1)|sqrt) end;
def c(f): map(select(f))|length;
def rows:
  map(select(.completed==true and (.odds|length)>0 and .odds[0].spread!=null))
  | map({d:.date, n:.neutral, h:(.teams|map(select(.home))[0]), a:(.teams|map(select(.home|not))[0]), o:.odds[0]})
  | map({d, n, hm:(.h.score-.a.score), tp:(.h.score+.a.score), s:.o.spread,
         so:(.o.homeTeamOdds.open.pointSpread.american|num),
         mh:.o.homeTeamOdds.moneyLine, ma:.o.awayTeamOdds.moneyLine,
         t:.o.overUnder, to:(.o.open.total.american|num)})
  | map(. + {sp:(.s|fabs), fm:(if .s<=0 then .hm else -.hm end),
             mf:(if .s<=0 then .mh else .ma end), md:(if .s<=0 then .ma else .mh end)})
  | map(. + {res:(.fm-.sp),
             pf:(if (.mf!=null and .md!=null) then ((.mf|imp)/((.mf|imp)+(.md|imp))) else null end),
             rf:(if .mf!=null then (.mf|imp) else null end)});
```

Field meanings: `s` home closing spread (negative = home favoured), `so` home opening spread, `hm` home margin,
`sp` absolute closing spread, `fm` favourite margin, `res` = `fm − sp`, `pf` proportional no-vig favourite
probability, `rf` quoted favourite probability, `t`/`to` closing/opening total, `tp` total points.

## Groupings

| Report section | Group key | Counted |
|---|---|---|
| §2 | `sp` ≤3, ≤7, ≤10, ≤14, ≤21, else | `fm>0`, `res>0`, `res==0`, mean and SD of `res` |
| §3.1 | `pf` <0.6, <0.7, <0.8, <0.9, <0.95, else | `fm>0`; ROI = mean of `(mf\|dec)-1` on a win, −1 on a loss |
| §3.2 | `mf` >−200, >−400, >−800, >−1500, else | same |
| §4.1 | none | `(hm\|fabs)==k`, `fm==k`, `fm==-k` |
| §4.2 | `(sp-k\|fabs)<=1` for k = 3, 7, 10, 14 | `fm==k`; `sp==k and fm==k`; `sp==k-0.5 and fm>=k`; `sp==k+0.5 and fm>k` |
| §5 | §2 buckets | `fm>=-3`, `fm>=-7`, `fm>=3`, `fm>=7`, `fm<=3`, `fm<=7`, `fm<=10`, `fm<=14`; `res>-c` and `res<c` for c = 7, 10, 14 |
| §6 | rows with `so!=null`; `mv = so - s`, `ro = hm + so`, `rc = hm + s` | mean `\|mv\|`; mean `\|ro\|`, `\|rc\|`; `(mv>0 and ro>0) or (mv<0 and ro<0)`; same with `rc` |
| §7 | date: <11-15, <12-01, <12-10, ==12-12, else; postseason also by `n` | §2 measures plus `tp>t`, mean and SD of `tp-t` |

## Hand arithmetic

Wilson intervals use z = 1.96. Paired standard errors in §6 are `sd(|ro|-|rc|)/sqrt(n)` with SD 3.374 (n = 282)
for spreads and 3.509 for totals. The slope SE is `15.7 / (sd(mv) * sqrt(n))` with `sd(mv)` = 3.437.
Normal probabilities in §5, §7 and §9 are from a standard table by linear interpolation.

## Not run

`q01_cla045_parquet_tables.py` (tables I, X, L of report §10). Untested.
