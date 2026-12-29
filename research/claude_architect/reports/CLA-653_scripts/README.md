# CLA-653 scripts and extracts

All programs are inline `jq`, run from the shell with absolute paths. `python3` script runs are refused in this runner, so `cla653_gap_live_gate.py` is a port that has **never been executed**. No SQLite database was opened. No graded result for any game on or after 2026-12-27 was read: `e645.jsonl` ends on Dec 26, `legs_feat.jsonl` on Dec 25, and `ev.jsonl` on Dec 26.

R below stands for `/workspace/master-betting/research/claude_architect/reports`. (I typed the full path in every command, because the runner refuses `$VAR`.)

## Inputs (re-used, read-only)

| File | Rows | Use |
|---|---:|---|
| `R/CLA-645_scripts/e645.jsonl` | 32,356 | Graded Kalshi tracker legs (NBA/NCAAB/NHL, Dec 3–26), first and last pre-tip quote |
| `R/CLA-114_scripts/ev.jsonl` | 1,878 | ESPN NBA injury-status transitions with the status time `d`, team `t`, ESPN game `g`, last-10 minutes `b10` |
| `R/CLA-189_scripts/legs_feat.jsonl` | 13,215 | NBA tracker legs with last-5/10/20 shares and per-stat half-life projection probability `qp` |

Time conventions: the tracker stores PT clock strings parsed as Z, so `e645` times + 28,800 s = true UTC, which is what `ev.jsonl` uses. I checked this on game 401910087: tip 1796317200 in e645 and 1796346000 in ev.

## Outputs

| File | Content |
|---|---|
| `n653.jsonl` | 15,312 NBA legs with news counts between the quotes (`nw` either team, `nws` same team), before the first quote (`npre`), and minutes from the latest Out event to the last quote (`age_news`, `age_news_s`) |
| `j653_light.jsonl` | 12,395 NBA legs joined to the last-10 light. Join key: ESPN game, market, rung, side, last ask, last bid; ambiguous keys dropped |
| `p1_move_by_news.json` | P1 |
| `p2_news_age_at_last_quote.json` | P2 |
| `p3_light_x_steam.json` | P3 |
| `p4_nhl_goalie_window.json` | P4 |
| `p5_nonews_robust_wf.json` | P5 (all games, including those with no news coverage) |
| `p6_halflife_proj_x_news.json` | P6 |
| `p7_covered_games_news_moves.json` | P7, the headline table: games covered by `ev.jsonl` only |
| `multiple_testing_ledger.jsonl` | 100 cells, 0 promoted |
| `cla653_gap_live_gate.py` | Shadow gate port (unexecuted) |

## Programs

### Join `n653.jsonl`

```
cat R/CLA-114_scripts/ev.jsonl R/CLA-645_scripts/e645.jsonl | jq -c -n 'def tm: {"UTAH":"UTA","GS":"GSW","NY":"NYK","SA":"SAS","NO":"NOP","WSH":"WAS"}[.] // .; reduce inputs as $r ({E:{},L:[]}; if ($r|has("ty")) then (if (($r.to // "")|test("Out")) and ((($r.fr // "")|test("Out"))|not) and ($r.b10 // 0) >= 20 and $r.d != null then .E[$r.g] += [{d:$r.d, t:($r.t|tm)}] else . end) elif $r.s == "nba" then .L += [$r] else . end) | .E as $E | .L[] | . as $x | (.l|split(":")[0]|split("-")) as $p | ($p[2][0:3]) as $pt | ($x.t0 + 28800) as $u0 | ($x.t1 + 28800) as $u1 | ($E[$x.g] // []) as $ev | {l, d, g, mk, sd:(.l|split(":")[1]), y, a0, b0, a1, b1, m0:((.a0+.b0)/2), m1:((.a1+.b1)/2), c1, lead1:(((.tip - .t1)/60)|floor), pt:$pt, nw:([$ev[]|select(.d > $u0 and .d <= $u1)]|length), nws:([$ev[]|select(.d > $u0 and .d <= $u1 and .t == $pt)]|length), npre:([$ev[]|select(.d <= $u0)]|length), age_news:([$ev[]|select(.d <= $u1)|(($u1 - .d)/60)]|min), age_news_s:([$ev[]|select(.d <= $u1 and .t == $pt)|(($u1 - .d)/60)]|min)}' > R/CLA-653_scripts/n653.jsonl
```

An "Out event" is a status row whose new status contains `Out`, whose previous status did not, for a player averaging 20+ minutes over his last 10 games. The team is taken from the first three letters of the ticker's player segment (`CHIBHIELD8` gives CHI). ESPN codes are mapped with `tm`.

### Shared helpers (prefixed to P1–P7)

```
def cse(f): (map(f)|add/length) as $mu | (group_by(.g) | map((map(f)|add) - (length*$mu))) as $s | ($s|length) as $G | (if $G > 1 then ((($s|map(.*.)|add) * $G/($G-1)) | sqrt) / (.|length) else null end);
def wf($k): (map(.d)|unique|sort) as $D | . as $A | [ $D[] as $t | select($t >= "2026-12-10") | ($A|map(select(.d < $t))) as $tr | ($A|map(select(.d == $t))) as $te | select(($te|length) > 0) | (if ($tr|length) > 0 then (($tr|map(.y-.m1)|add/length) * (($tr|length)/(($tr|length)+$k))) else 0 end) as $del | {t:$t, n:($te|length), del:$del, bm:($te|map((.m1-.y)*(.m1-.y))|add), bo:($te|map(((([([.m1+$del,0.995]|min),0.005]|max)) - .y) as $e | $e*$e)|add)} ] | {dates:length, legs:(map(.n)|add), brier_mid:((map(.bm)|add)/(map(.n)|add)*100000|round/100000), brier_off:((map(.bo)|add)/(map(.n)|add)*100000|round/100000), days_better:(map(select(.bo < .bm))|length), days_worse:(map(select(.bo > .bm))|length), last_del:(last.del*1000|round/10)};
```

`cse` is a game-clustered SE of a mean residual. `wf($k)` is an expanding-window offset fitted on dates before each test date (from Dec 10), shrunk by n/(n+k), clipped to [0.005, 0.995], and scored by Brier against the last mid.

### Screen set (P1, P5, P7)

```
select((.a0-.b0) <= 0.0501 and .b0 >= 0.30 and .m0 >= 0.85 and .a0 <= 0.99 and (.a1-.b1) <= 0.0501 and .b1 >= 0.30)
```

Steam: `against` if m1 − m0 ≤ −0.02, `with` if ≥ +0.02, else `flat`. News class: `same_team` if `nws > 0`, `opp_team` if `nw > 0`, else `no_news`.

### P7 (headline): covered games only

```
cat R/CLA-114_scripts/ev.jsonl R/CLA-653_scripts/n653.jsonl | jq -s -c '<cse> <cell> <wf> (map(select(has("ty")) | .g) | unique) as $EG | map(select(has("age_news")) | select(.g as $g | $EG | index($g)) | <screen set>) | map(. + {st:…, nc:…, half:(if .d <= "2026-12-13" then "H1" else "H2" end)}) | {panel:…, by_steam_news:[group_by(.st, .nc)[] | …], against_by_half:…, against_nonews_by_side:…, against_nonews_3c:(map(select((.m1-.m0) <= -0.0299 and .nc == "no_news")) | cell), wf_nonews_against_k100:(… | wf(100)), wf_nonews_against_k0:(… | wf(0)), wf_news_against_k100:(map(select(.st == "against" and .nc != "no_news")) | wf(100)), diff_nonews_minus_news:…}' > R/CLA-653_scripts/p7_covered_games_news_moves.json
```

The program bodies of P1 and P5 are the same with the covered-game filter removed. In P1 and P5 the halves split at Dec 14; in P7 they split at Dec 13.

`cell` = `{n, games, dates, hit, a0, m0, m1, r_a0, r_m0, r_m1, se_m1}` in percent, where `r_x` = mean(y − x).

### P2

The last book must be clean (width ≤ 5c, bid ≥ 0.30) with m1 ≥ 0.85 and a1 ≤ 0.99. Buckets of `age_news` / `age_news_s`: none, 0–20, 20–60, 60–180 and 180+ minutes. Group by bucket, and by bucket × side.

### P3

The input is `j653_light.jsonl`. The last book must be clean with m1 ≥ 0.90 and `l10` not null. Light: green if `l10` = 1, yellow if 0.9, red if ≤ 0.8 (CLA-189). Group by light × steam. The red cells are split by half at Dec 14.

### P4

Input `e645.jsonl` with `s == "nhl"`. Keep tips at 15:30 PT or later, so `tip % 86400 ≥ 55800`, and require clean books at both quotes. The flags are `pre0 = t0 < gameday + 52200` (14:30 PT) and `pre1 = t1 < gameday + 52200`. Group by (pre0, pre1), and by (pre0, pre1, side) for m0 ≥ 0.85. The output includes the absolute drift and the Brier score at each quote.

### P6

`legs_feat.jsonl` and `n653.jsonl` are joined on the P3 key. Each row gets x = `qp` − m1 and r = y − m1. Fit an OLS slope of r on x by news state:

- `same_team_out_6h`: `age_news_s` ≤ 360.
- `same_between`: `nws` > 0.
- otherwise none.

The SEs are naive, not clustered.

## Check values

- `n653.jsonl`: 15,312 rows. Screen set: 5,513 legs, 117 games, 18 dates. Covered screen set: 4,016 legs, 87 games, 15 dates.
- `ev.jsonl`: 161 qualifying Out events in 82 games. It covers 136 games and none of the panel games on Dec 22, 23 or 26.
- P7 no-news AGAINST: 160 legs, hit 82.5, last mid 86.8.
