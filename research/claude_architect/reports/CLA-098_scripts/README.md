# CLA-098 helper files

Support files for `../cla-098_post_mortem_counterfactual_pipeline_two_sided_counterfactual.md`.

| File | What it is |
|---|---|
| `pm_two_sided.py` | Prototype module (standard library only). **Not executed**: the runner refused `python3`, including `--selftest`. Run `python3 -I pm_two_sided.py --selftest` first and expect `SELFTEST PASS`. |
| `daily_report_template.md` | The daily report layout. |
| `shadow_schema.json` | Field lists for the five shadow output files. |
| `placed_board.jsonl` | 4,813 distinct placed legs (Dec 1 to 25) joined to the board: last pre-tip ask and mid, next safer rungs `s1`, `s2`, next tighter rung `t1`. A copy of repo data; can be deleted. |

Every number in the report labelled [V] came from a one-line `jq` program run from the repo root on 2026-12-26. No SQLite file was opened. Inputs:

- `research/loss_autopsy/legs_all.jsonl` (8,440 ticket-leg slots, Dec 1 to 25)
- `research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl` (25,712 board legs with first and last pre-tip quote)
- `research/claude_architect/reports/CLA-079_scripts/obs.jsonl` (combo fills and quotes)
- `research/claude_architect/reports/CLA-088_scripts/legs_all.jsonl`, `legs_u.jsonl` (graded Dabble slip legs)
- `data/real_kalshi_combos.jsonl` (quote age and quote-to-fill fields)
- `research/loss_autopsy/clv_execution_audit.json`, `calibration_leakage_ledger.json`, `postmortems/postmortem_all.md` (output of the existing pipeline)

## Definitions shared by the programs

- Distinct leg: `group_by(.slate_date + "|" + .ticker + "|" + .side)`; the ask is the mean over slots.
- `hit` is 1 for `result == "hit"`, 0 for `"miss"`; voids are dropped.
- Ladder step: 5 for `KXNBAPTS`, 2 for `KXNBAREB` and `KXNBAAST`, 1 for `KXNBA3PT` and the NHL series. Lowest rung assumed equal to one step.
- Safer rung: YES at `thr - step` (exists only when `thr - step >= step`), NO at `thr + step`. Safer-rung result from the realized stat: YES `actual >= thr - step`, NO `actual < thr + step`.
- Tighter rung: the mirror image.
- Game cluster: `slate_date | event_id` (or the second ticker segment). Clustered SE of a mean residual: `sqrt(sum over clusters of (sum of (hit - ask - mean))^2) / n`.
- Regular-series twin of a protected ticker: `sub("PROT-"; "-")`.

## P1. Board join (builds `placed_board.jsonl`)

`jq -s -c '<program>' CLA-090_scripts/legs_fl.jsonl research/loss_autopsy/legs_all.jsonl`. It took about three minutes: the `reduce` that appends to each ladder is slow, so run it in the background.

```
(map(select(.tk != null))) as $B | (map(select(.tk == null and .ticker != null and (.result == "hit" or .result == "miss")))) as $P
| ($B | reduce .[] as $r ({b: {}, lad: {}}; (($r.tk | split("-") | .[0:-1] | join("-")) + "|" + $r.sd) as $base
    | .b[$r.tk + "|" + $r.sd] = {la: $r.la, lm: $r.lm, fa: $r.fa, fm: $r.fm, ft: $r.ft, lt: $r.lt, tip: $r.tip, hit: $r.hit, thr: $r.thr, gid: $r.gid}
    | .lad[$base] += [{thr: $r.thr, la: $r.la, lm: $r.lm, hit: $r.hit}])) as $S
| $P | group_by(.slate_date + "|" + .ticker + "|" + .side) | .[] | . as $g | .[0] as $f
| ($f.ticker | sub("PROT-"; "-")) as $tw | ($S.b[$tw + "|" + $f.side]) as $bd
| ((($tw | split("-") | .[0:-1] | join("-")) + "|" + $f.side) as $base | ($S.lad[$base] // []) | map(select(.thr != null)) | sort_by(.thr)) as $lad
| ($bd.thr // $f.thr) as $t
| (if $t == null then [] elif $f.side == "yes" then ($lad | map(select(.thr < $t)) | reverse) else ($lad | map(select(.thr > $t))) end) as $safer
| (if $t == null then [] elif $f.side == "yes" then ($lad | map(select(.thr > $t))) else ($lad | map(select(.thr < $t)) | reverse) end) as $tight
| {d: $f.slate_date, tk: $f.ticker, sd: $f.side, sport: $f.sport, market: $f.market, prot: ($f.market | test("PROT")), player: $f.player, thr: $f.thr, actual: $f.actual,
   hit: (if $f.result == "hit" then 1 else 0 end), ask: (mean of non-null slot asks), nslot: ($g | length), ntick: ($g | map(.tag) | unique | length),
   ks: (sum over missed slots of 1 / .ticket_n_missed), p0: ($g | map(.placed) | min), ev: $f.event_id, bd: $bd, s1: $safer[0], s2: $safer[1], t1: $tight[0]}
```

## P2. Rung outcomes from the realized stat (report 3.1)

`jq -s -c` on `legs_all.jsonl`: keep NBA and NHL prop series with `actual` and `thr`, take distinct legs, then per `sport | family | side | prot` count `hits`, `miss`, misses with no safer rung, misses the safer rung rescues, and hits the tighter rung loses, using the shared definitions. The ticket view (report 3.5) groups slots by `slate_date | tag` and counts rescued misses per ticket.

## P3. Priced safer rung (report 3.2)

`jq -s -c` on `placed_board.jsonl`, rows with `bd.la`, `s1.la` and `s1.hit`: mean `hit` and `s1.hit`, mean `bd.la` and `s1.la`, `ln(mean hit / mean ask)` for each rung, and `mean(ln(s1.la / bd.la))` as the payout cost of one swap. The tighter-rung mirror uses rows with `t1`.

## P4. Price-matched other-player pool (report 3.3)

`jq -s -c '<program>' legs_fl.jsonl legs_all.jsonl`:

```
(map(select(.tk == null and .ticker != null and (.result == "hit" or .result == "miss")))
 | reduce .[] as $r ({t: {}, b: {}}; ($r.ticker | sub("PROT-"; "-")) as $tw | .t[$tw + "|" + $r.side] = 1
     | .b[($tw | split("-") | .[0:-1] | join("-")) + "|" + $r.side] = 1)) as $T
| map(select(.tk != null and (.s == "nba" or .s == "nhl") and .la != null and .lm != null and (.la - .lm) <= 0.0201 and .hit != null))
| map(. + {taken: ($T.t[.tk + "|" + .sd] != null), samepl: ($T.b[(.tk | split("-") | .[0:-1] | join("-")) + "|" + .sd] != null),
           dt: .tip[0:10], st: (.tip[0:10] + "|" + .m + "|" + .sd + "|" + ((.la * 50 + 0.0001 | floor) | tostring))})
| group_by(.st) | map({dt: .[0].dt, T: map(select(.taken)), P: map(select((.taken | not) and (.samepl | not)))}
                      | select((.T | length) >= 1 and (.P | length) >= 3) | {dt, nT, hT, hP: (pool hit rate), aT, aP})
| difference = sum(hT - nT * hP) / sum(nT); SE = sqrt(sum over dates of (num_d - difference * den_d)^2) / sum(nT)
```

## P5. Same-player ladders (report 4.2)

`jq -s -c` on `legs_all.jsonl`: group prop slots by `slate_date | player | series without PROT | side`, keep groups with two or more distinct `thr`. The safest rung is the maximum `thr` for NO and the minimum for YES. Per other rung: `hit`, mean ask, slots, `later` (first placement after the safest rung's first placement) and `bust_band` (safest rung hit, this rung missed).

## P6. NO legs by series, rung and cushion (report 4.1)

`jq -s -c` on `legs_all.jsonl`: NBA NO legs in `KXNBAREB|KXNBAPTS|KXNBAAST|KXNBA3PT` (protected variants folded in) with an ask, distinct by `slate_date | ticker`; cushion = `(thr - l10_mean) / step`; residual and game-clustered SE per group. BP-87 status: rebounds `thr >= 16 and ask >= 0.92`, points `thr >= 35 and ask >= 0.92`.

## P7. CLV (report 5)

`jq -s -c` on `placed_board.jsonl`, unprotected legs with `bd.la` and a full placement timestamp: `ca = bd.la - ask`, `cm = bd.lm - ask`, `half = bd.la - bd.lm`, `hrs = (tip - p0) / 3600` from the first 19 characters of each timestamp. Buckets of `ca`: at most -2c, (-2c, 0), 0, (0, 2c), at least 2c.

## P8. Execution (report 6)

`jq -s -c` on `obs.jsonl`, rows with `src == "fill"`, `all_core`, `A`, `P`, `n`: `keep = A / P`, `lh = ln(P / A)`, per-leg haircut `1 - exp(-lh / n)`, fee term `ln((cost + fee) / cost)`. Two-regressor least squares through the origin of `lh` on `n` and `n - n_games` by the normal equations. Quote age and slippage: `data/real_kalshi_combos.jsonl` rows with `quote_age_s`, `filled_pct_of_posted - pct_of_posted_quote`.

## P9. Walk-forward calibration and flag test (report 7)

`jq -s -c` on `legs_all.jsonl`:

```
distinct priced legs -> {d, sport, side, ask, cp: .cal_p, hit, g, lt, c1: sport|leg type|price band, c2: sport|series|side}
| group_by(.d) | reduce .[] as $day ({cells: {}, out: [], k: 0};
    .cells as $c | .k as $k
    | .out += ($day | map(. as $l | ($c[$l.c1] // {n:0,h:0,a:0}) as $x | ($c[$l.c2] // {n:0,h:0,a:0}) as $y
        | $l + {fold: $k, pw: clip($l.ask + ($x.h - $x.a) / ($x.n + 100)),
                f1: ($x.n >= 30 and ($x.h - $x.a) / $x.n <= -0.03),
                f2: ($y.n >= 15 and ($y.h - $y.a) / $y.n <= -0.03 and wilson_upper($y.h; $y.n) < $y.a / $y.n)}))
    | .cells = (add this day to both cells) | .k += 1)
| .out | map(select(.fold >= 4))
```

`f2` is the rule `pm_calibration.flags` calls `hit_rate_significantly_below_price`, applied to an expanding window.

## P10. Dabble (report 8)

`jq -s -c` on `CLA-088_scripts/legs_all.jsonl`: slips with 16 legs, all graded; misses per slip; expected misses `sum(1 - pe)` and `sum(1 - q)`; table payout `[10000, 250, 20, 8, 3, 1, 0.5]` by misses, with one and two fewer misses. `legs_u.jsonl`: per league and side, hit rate, Brier of `pe` and `q` on paired rows, misses and hits with `|actual - line| <= 0.5`.

## Traps met

- `python3 --version` runs; any script or `-c` is refused.
- Some `placed` values in `legs_all.jsonl` are a bare date. Check `length >= 19` before `fromdateiso8601`.
- `KXNBASTL` contains the substring `AST`. Match series by full name.
- The board keeps few rungs above about 95c, so a priced safer rung exists for only 168 of 2,144 board-matched prop legs.
- `clv_execution_audit.json` on disk is the latest-slate run (20 combos). The full-history tables are in `postmortems/postmortem_all.md`.
