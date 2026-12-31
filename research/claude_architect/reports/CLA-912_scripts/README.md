# CLA-912 scripts and extracts

Walk-forward validation of foul-trouble rate (catalog NBA-09), pass 4. Research only. Built 2026-12-30 by Claude Architect worker 5.

Every number came from inline single-line `jq` programs (`python3` needs approval in this runner). `cla912_foul_wf_shadow.py` is an unexecuted port.
No SQLite database, parquet file or network source was opened. No outcome for a game on or after the 2026-12-27 slate was read; the newest outcome used is 2026-12-26.

`R = /workspace/master-betting/research/claude_architect/reports` (real commands used absolute paths on both sides of `>`).

## Files

| File | Rows | Content |
|---|---:|---|
| `stage_a_pg.jsonl` | 7,578 | Player-game foul states, 344 games, slates Oct 20 to Dec 25. Same fields as the lost `CLA-236_scripts/stage_a_pg.jsonl`: `g dt slate id nm t opp ha pos st min pf fta pts reb ast q` (fouls by period) `hq ev{q1,h1,f,q3,p5,fo} tb sot o120 bsec h{p,r,a}` (half splits) `ot` |
| `games912.jsonl` | 344 | `g dt slate ou sp det h{t,s,ls} a{t,s,ls} off np` (DraftKings total and home spread from `pickcenter[0]`, scores, officials, periods) |
| `wf912.jsonl` | 20 + 5,944 | Weight rows (`wrow: 1`, `d`, `side`, `ntr`, `ntrp`, `w1` [a, b], `w2` [a, b, c], `w3` [a, b, c, c2, c3], `wp` pooled-side M2) then out-of-fold legs: `sd g id nm mk thr side ask bid ml hit e y st pos an ftr pf36 x1 x2 min b10 pf f1 fq1 mean p1 p2 p3 pp` (event-space probabilities) |
| `placed912.jsonl` | 1 + 3,051 | Parity line, then placed NBA player legs from `CLA-794_scripts/u794.jsonl` with `series side rung a est y mp ncand id nm ftr n b10 sr10 ld` |
| `summary_dates.jsonl` | 346 | `g dt done` for every raw summary (header fields only; includes the two sealed Dec 27 games, no scores) |
| `multiple_testing_ledger.jsonl` | 9 | 217 cells, 0 promoted |
| `cla912_foul_wf_shadow.py` | | Unexecuted Python port (as-of rate, fit, walk-forward, shadow row) |

For a NO leg use `1 - p` to get the leg probability.

## Inputs (read-only)

- `data/raw/nba_v2/summary/4019*.json` (346 files; 344 before the Dec 27 slate)
- `R/CLA-236_scripts/prior_2025_26.jsonl`, `R/CLA-236_scripts/stage_a_foul_states.jq`
- `R/CLA-610_scripts/lv.jsonl`, `R/CLA-610_scripts/mv610.jsonl`
- `R/CLA-794_scripts/u794.jsonl`

## P0. Stage A rebuild

`cat data/raw/nba_v2/summary/4019*.json | jq -c '<stage_a_foul_states.jq body>' > stage_a_pg.jsonl`, with one line added directly after `$slate` is bound:

```
| select($slate < "2026-12-27")
```

Slate = `((dt[0:16] + ":00Z" | fromdateiso8601) - 36000 | todate)[0:10]`. The select runs before plays or box fields are read.

`games912.jsonl` uses the same header select, then `{g, dt, slate, ou: pickcenter[0].overUnder, sp: pickcenter[0].spread, h, a, off, np}`.

## P1. Walk-forward (`wf912.jsonl`)

Helpers `lg`, `sig`, `clip`, `dot`, `solve`, `fit` are the ones in `R/CLA-904_scripts/README.md` (8 Newton steps, start at slope 1 on column 1, ridge on columns 2 and up).

`cat lv.jsonl | jq -s -c '<helpers> BODY' > wf912.jsonl`, BODY:

```
map(select((.ask - .bid) < 0.05)) | map(((.ask + .bid) / 2) as $m | (if .side == "yes" then $m else 1 - $m end | clip(0.005; 0.995)) as $e | . + {ml: $m, e: $e, y: (if .side == "yes" then .hit else 1 - .hit end), x1: (((.ftr - 0.10) * 10) | clip(0 - 1; 3)), x2: ((.pf36 - 3) | clip(0 - 2; 3))} | . + {xv: [1, (.e | lg), .x1, .x2, (.x1 * .st)]}) | . as $all | (map(.sd) | unique) as $D | range(5; ($D | length)) as $i | $D[$i] as $d | ($all | map(select(.sd < $d))) as $trp | fit($trp; 3; 1) as $wp | ("yes", "no") as $s | ($trp | map(select(.side == $s))) as $tr | ($all | map(select(.side == $s and .sd == $d))) as $te | fit($tr; 2; 1) as $w1 | fit($tr; 3; 1) as $w2 | fit($tr; 5; 1) as $w3 | ({wrow: 1, d: $d, side: $s, ntr: ($tr | length), ntrp: ($trp | length), w1: $w1, w2: $w2, w3: $w3, wp: $wp}), ($te[] | {sd, g, id, nm, mk, thr, side, ask, bid, ml, hit, e, y, st, pos, an, ftr, pf36, x1, x2, min, b10, pf, f1, fq1, mean, p1: (dot($w1; .xv[0:2]) | sig), p2: (dot($w2; .xv[0:3]) | sig), p3: (dot($w3; .xv) | sig), pp: (dot($wp; .xv[0:3]) | sig)})
```

Finished inside one foreground call (not timed). Output is emitted per fold at the top level, so finished folds survive a timeout.

## P2. Scoring (report 6.2 to 6.5, 6.10)

On `wf912.jsonl` rows without `wrow`:

```
def tt(f; k): (group_by(k) | map(map(f) | add)) as $c | ($c|length) as $C | (($c|add)/$C) as $m | (($c | map((. - $m)*(. - $m)) | add) / ($C - 1) | sqrt) as $sd | $m / ($sd / ($C|sqrt));
def br(f): (map((f - .y) * (f - .y)) | add / length);
def sc(r; f): (map(f) | add / length) as $m | (map((f - $m) * (f - $m)) | add / length | sqrt) as $s | (map(r) | add / length) as $rm | (group_by(.sd) | map(map(((f - $m) / $s) * ((r) - $rm)) | add)) as $c | ($c | add) as $S | {pts: ($S / length * 100), z: ($S / ($c | map(. * .) | add | sqrt))};
def cse(f): (map(f) | add / length) as $m | ((group_by(.g) | map(map(f - $m) | add) | map(. * .) | add | sqrt) / length);
```

- Gain of arm B over arm A: `br(A) - br(B)`; t = `tt(((A - .y) * (A - .y)) - ((B - .y) * (B - .y)); .sd)` (date clusters) or `; .g` (game clusters). M0 is `.e`.
- Classes: `.side` with `.ml >= 0.9`, `0.8 <= .ml < 0.9`, all; and `.ml >= 0.9` by `.mk`.
- Slope: `sc(.y - .e; .x1)` in event space.
- Tercile cuts: sorted `ftr` of tight `lv` legs dated before 2026-12-08 at indices `floor(n / 3)` and `floor(2n / 3)`: 0.070741, 0.132902 (n 1,582). Cells use `cse(.hit - .ml)`.
- Realised state: event = `.f1 >= 3 or .fq1 >= 2`; fouled out = `.pf >= 6`.
- Mechanism table: `unique_by(.g + "_" + .id)` of rows with `.b10 != null`; minutes change = `.min - .b10`; short = `.min < 0.8 * .b10`.

## P3. Slate selection (report 6.8)

```
def pick(f; $n): group_by(.sd) | map((sort_by(0 - f) | reduce .[] as $r ({ids: {}, out: []}; if (.out | length) < $n and (.ids[$r.id] == null) then .ids[$r.id] = 1 | .out += [$r] else . end) | .out));
```

Pools: `.side == "yes" and .ml >= 0.9`, and `.ml >= 0.9` (both sides). Rankers: `.ml`; leg-space `p2` and `pp`; `.ml` on the pool with `.ftr < 0.15` or `< 0.20`; `.ftr`; `0 - .ftr`. Mean ln posted multiple = per-slate sum of `0 - (.ask | log)`, averaged over slates.

## P4. Placed legs (`placed912.jsonl`, report 6.6 and 6.7)

`cat stage_a_pg.jsonl prior_2025_26.jsonl u794.jsonl lv.jsonl | jq -s -c`:

- Player key: display name split on spaces, suffix tokens (`Jr.`, `Sr.`, `II`, `III`, `IV`, `V`) dropped, first letter of the first token + last token, upper case, letters only.
- Ticker: third dash field, leading capital run; first 3 letters = team, remainder = key plus optional junk. Try prefixes of the remainder from longest to length 3 against the key table.
- Team check: candidate's last team before the leg date, mapped `GS->GSW NY->NYK SA->SAS NO->NOP UTAH->UTA WSH->WAS`, must equal the ticker team, and exactly one candidate must survive.
- `asof(id; D)`: rows with `.slate < D`; `ftr = (nft + 10 * p0) / (n + 10)`, `p0 = (e25 + 20 * 0.0910) / (g25 + 20)`.
- Series kept: `^KXNBA(PTS|REB|AST|3PT|PRA|BLK|STL)(PROT)?$`, sport `nba`, rows with a date `d`.
- Analysis filter: `id != null and est != null and y != null and n >= 5`. Game cluster = Kalshi game token `g`.
- Outside dates: `2026-12-01, -02, -22, -23, -26` (not in the `lv` sample).
- Frozen shift: `p2 = sig(lg(e) + c * x1)`, `c = -0.1466` for `d <= 2026-12-21`, else `-0.0943` (the YES fold weights for Dec 21 and Dec 25).

## P5. Totals (report 6.9)

`cat stage_a_pg.jsonl games912.jsonl | jq -s -c`: team-game rows from stage A (`te` = players with `ev.f`, `tes` = starters only, `pf`); `tm(t; dt)` = mean over the team's games with `.dt < dt`, null under 5 games; `gft = H.te + A.te`, `gfts`, `gpf`, `dft = H.te - A.te`; `res = h.s + a.s - ou`; `mres = (h.s - a.s) + sp`. Train `slate < 2026-12-01`, test otherwise. Simple OLS t (one row per game).

## Golden values

| Check | Value |
|---|---|
| Stage A rows / games | 7,578 / 344 |
| `lv` legs joined to `mv610` / mid equal | 7,905 / 7,905 |
| Tight legs (15 dates) | 7,526 |
| As-of rate parity with `lv.ftr` | 1,078 of 1,078 |
| Out-of-fold legs / dates / games | 5,944 / 10 / 70 |
| YES 90%+ legs, hit, mid | 430, 92.56%, 92.59% |
| NO 90%+ legs, hit, mid | 1,077, 93.69%, 93.56% |
| YES 90%+ M2 vs M1 gain (1e-4), t | 0.00, 0.00 |
| NO 90%+ M2 vs M1 gain (1e-4), t | +0.58, 0.65 |
| NO 90%+ `FT_HI20` cell | 143 of 147, +3.58 +/- 1.59 |
| Placed legs kept / matched / usable | 3,051 / 3,025 / 3,004 |
| Placed protected YES usable, hit, est | 650, 85.08%, 88.00% |
| Protected ask 0.96+ | 78 of 78 |
| Totals usable games, residual SD | 266, 17.2 |

## Traps met

- `python3 script.py` and `python3 -c` are refused. A `jq -r '... | @tsv' dir/*.json > out` call was refused (cause not isolated: glob argument or `@tsv`), as was the same call followed by `; wc`. `cat files | jq -c ... > out` with absolute paths works.
- Lost extracts (not on disk on 2026-12-30): `CLA-146_scripts/{fg,legs146}.jsonl`, `CLA-236_scripts/{stage_a_pg,stage_b_asof,legs236,fwd26_legs}.jsonl`, `CLA-331_scripts/{legsx,d27_tickets_prebet}.jsonl` and the NCAAB tables, `CLA-425_scripts/p425.jsonl`. `CLA-610_scripts/lv.jsonl` survives and carries the as-of rate for Dec 3 to 25 legs.
- `lv.jsonl` field `sd` is the slate date and `side` is the side. In `mv610.jsonl` and the CLA-904 files `sd` is the side.
- `lv.jsonl` field `st` is tonight's confirmed starter flag, not an as-of feature.
- `u794.jsonl` `est` on protected legs is ask minus 1c, not a two-sided mid.
- Some tickers carry a position code after the surname in place of a jersey number (`DETKHUERTERSF`), so match by prefix, not suffix.
- The protected-floor result "flagged legs hit more" is Dec 21 only. Report any protected split with and without that date.
