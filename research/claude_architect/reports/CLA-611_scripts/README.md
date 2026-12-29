# CLA-611 scripts and extracts

NBA-10 (opponent free-throw drawing, CTG usage) × live news, sharp steam and in-game state. Research only.
Every program ran as inline `jq` (python3 is refused in this runner). `cla611_ft_live_gate.py` was **never executed**; run `python3 cla611_ft_live_gate.py --selftest` first.
No SQLite database was opened. The newest outcome used is the Dec 25 slate (max halftime wall clock 2026-12-26T04:44Z).

## Extracts

| File | Rows | Content |
|---|---:|---|
| `hq611.jsonl` | 344 games | Per player per quarter (Q1-4, OT) points/FTA/FTM; team fouls (non-offensive, non-technical, non-double) and team FTA per quarter (keyed by ESPN team id); halftime `hw` and Q3-end `q3w` wall clocks. Validated vs `CLA-147_scripts/g147.jsonl`: pts 6,715/6,717, FTA 6,715/6,717, FTM 6,717/6,717 equal |
| `mv611.jsonl` | 6,568 | Kalshi points contract-sides: last pre-tip mid `ml`, ask `al`, width `wl`, `tl` minutes before tip, first quote inside T-6h `me`/`te` |
| `j611.jsonl` | 3,470 | `mv611` × `CLA-147_scripts/legs147x.jsonl` panel points legs (gid + letters-only name + rung + side); `ask147 == al` on all rows |
| `j611b.jsonl` | 3,470 | + teammate Out news from `CLA-114_scripts/ev.jsonl` (b10 >= 20, min 0, stamped before tip): `nout`, `outpts`, `outfta`, `out_pre_q`, `out_lag` |
| `pg611.jsonl` | 5,221 | Player-game halftime table (5+ prior games): `ptm`, `ftam`, `minm` as-of; `h1p`, `h2p`, `h1a`, `h2a`, `h1m`; `pf1` own first-half PF (from `CLA-033_scripts/pq_2026_27.jsonl`); `of1` opponent first-half team fouls; `ta1`/`ta2` own team FTA by half |
| `ht_wf611.json` | 1 | Halftime walk-forward (arms A0-A3), Brier, per-game gain t, calibration |

## Programs (as run; paths relative to `research/claude_architect/reports/`, absolute paths were used)

P1 `hq611`:
```
cat data/raw/nba_v2/summary/4019*.json | jq -c '(.header.id // .header.competitions[0].id) as $g | [.plays[]? | {p: (.period.number // 0), tt: (.type.text // ""), tm: (.team.id // ""), a: (.participants[0].athlete.id // ""), sv: (if .scoringPlay then (.scoreValue // 0) else 0 end), x: (.text // ""), w: (.wallclock // "")}] as $P | ($P | map(select(.p == 2)) | last | .w) as $hw | ($P | map(select(.p == 3)) | last | .w) as $q3w | {g: $g, hw: $hw, q3w: $q3w, tf: ($P | map(select((.tt | test("Foul")) and (.tt | test("Offensive|Technical|Turnover|Double") | not))) | group_by(.tm) | map({t: .[0].tm, q: [range(1;6) as $q | map(select(if $q == 5 then .p >= 5 else .p == $q end)) | length]})), tfta: (... same with test("Free Throw") ...), pl: ($P | map(select(.a != "" and ((.tt | test("Free Throw")) or .sv > 0))) | group_by(.a) | map({id: .[0].a, t: .[0].tm, q: [range(1;6) as $q | map(select(if $q == 5 then .p >= 5 else .p == $q end)) | {pts: (map(.sv)|add // 0), fta: (map(select(.tt | test("Free Throw")))|length), ftm: (map(select((.tt | test("Free Throw")) and .sv > 0))|length)}]}))}' > CLA-611_scripts/hq611.jsonl
```

P2 `mv611`: CLA-602 P1 with `.m == "player_points"`, plus `gm`; T-6h first quote via `. as $s | $s | map(select(.t >= ($s[0].tip - 21600))) | first`.

P3 `j611`: `cat mv611 legs147x | jq -n` reduce; panel rows with `mk == "player_points"` keyed `g_nk(nm)_thr_side`; output adds `dt hit id opp ask147 bid147 pmin mup f inbox`.

P4 `j611b`: `cat ev.jsonl g147.jsonl j611.jsonl | jq -n` reduce dispatching on `tseen` / `players`; Outs = `to` startswith Out, `min == 0`, `d < tip`, `b10 >= 20`, earliest per id+game; absent-player prior means from g147 games with date < tip date and min > 0; `out_pre_q` = Out stamped before `tip - tl*60`.

P5 `pg611`: `cat g147 pq_2026_27 hq611 | jq -n` reduce; history `$H` from g147 sorted by date; rows need 5+ prior games and min > 0; team id ↔ abbreviation from g147 `teams`.

Shared cell helpers (game-clustered SE of residual vs last mid):
```
def cse(f): (map(f) | add / length) as $m | (group_by(.g) | map(map(f - $m) | add) | map(. * .) | add | sqrt) / length;
def st: {n: length, gm: (map(.g)|unique|length), hit: (map(.hit)|add/length*1000|round/10), ml: (map(.ml)|add/length*1000|round/10), rl: (map(.hit - .ml)|add/length*1000|round/10), se: (cse(.hit - .ml)*1000|round/10)};
```
Cells (report §3-§5): filter `.f != null and .wl <= 0.05`; buckets `dfl <= -0.08` stingy, `>= 0.08` soft; `dep >= 1.3` FT-dependent, `<= 0.7` light; `usg >= 0.25` high, `<= 0.18` low; Kalshi move `ml - me` ±0.02; DK move `tc - to` ±2 from `CLA-113_scripts/games_nba.jsonl`.

Walk-forward (report §4-§5), CLA-602 form: shift = mean(hit − ml) on Dec 3–14 flagged legs × n/(n+100), applied to Dec 15–25 flagged legs, clamped [0.005, 0.995]; gain = Brier(mid) − Brier(shifted), t over per-game summed gains (all test games).

Within-game slopes (report §6.1): univariate OLS with game-clustered sandwich on `pg611` rows with `minm >= 20`; expected half FTA = `ftam/2`, half points = `ptm/2`; league `of1` mean 9.0.

Halftime walk-forward (report §6.2): `cat pg611 j611b | jq -n`; over-event `yo` = hit (YES) or 1 − hit (NO); dedupe by game + rung + `mu2`; drop `need <= 0`; `z = (need − 0.5 − mu2)/sqrt(mu2+1)`; Newton logistic (8 steps, ridge 0.001), arms `[1,z]`, `+s1`, `+of`, `+pf1>=3`; train `dt <= 2026-12-14`.

Box mechanism (report §5.2): `pg611` grouped by team, sorted by date; absent = played 20+ min in previous team game and missing today; `outp` = Σ absent `ptm`; `dep = ftam*0.78/ptm/0.17`.

Tail totals (report §7): `feat147.jsonl` `rt == "tg"` rows with `F.n >= 8`, `FO.n >= 8`; `ft_t = ln(F.O fta/fga / L) + ln(FO.D fta/fga / L)`; game value = sum of both sides; y = total − `ln.tot`. Trap: a jq program containing the word `env` is refused; the field is named `fe`.

Post-mortem (report §8): YES legs × `pg611` on game + id; FT-caused if `(ftam − fta) × 0.78 >= k − pts`.
