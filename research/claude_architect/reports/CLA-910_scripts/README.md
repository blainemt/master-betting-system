# CLA-910 scripts: walk-forward validation of self-created shot creation and efficiency (NBA-07), pass 4

Claude Architect worker 2, 2026-12-30, about 4:20 to 4:35 AM PT. Research and shadow prototype only.

- Every number came from inline single-quoted `jq` programs. `cla910_creation_tier_shadow.py` is **unexecuted** (`python3 -c` needs approval in this runner); its self-check has not been run.
- No SQLite database, `-wal`/`-shm`, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Holdout:** the newest graded game is 2026-12-26. Both source extracts (CLA-781 `g781.jsonl`, CLA-792 `P4_placed.jsonl`) were cut at Dec 26 before outcomes were joined. No Dec 27+ outcome was read.

Paths below: `S` = this directory, `J1` = `../CLA-608_scripts/j1.jsonl`, `G781` = `../CLA-781_scripts/g781.jsonl`, `P4` = `../CLA-792_scripts/P4_placed.jsonl`, `DAB` = `../CLA-423_scripts/dabble423.jsonl`. Type them in full (absolute) when pasting; `cd` plus a redirect is refused.

## Files

| File | Rows | What |
|---|---:|---|
| `tok910.jsonl` | 974 | As-of creation features per Kalshi player token and slate date, from `J1` (216 players, 15 dates Dec 3–25). Fields `tok, dt, sc36, scs, um, scm, a3sh, m20, min20, pl`. Each row uses only games before `dt` (CLA-145 build) |
| `p910_all.jsonl` | 15,094 | `G781` NBA legs with a mid; rows without an as-of feature carry `miss: 1` |
| `p910.jsonl` | 12,845 | **Main panel.** NBA tracker prop legs (PTS 3,343, REB 3,563, AST 2,556, 3PT 3,383), 18 dates Dec 3–26, 117 games, decision quote at tip − 30 min, joined to the last `tok910` row dated on or before the slate. Fields `l, ser, side, k, g, d, y, m (mid), w (width, cents), a (ask), qa, V, tok, fdt, sc36, scs, um, scm, a3sh, m20, min20, tier` |
| `wf910.jsonl` | 5,343 | Expanding-window walk-forward predictions for legs with mid ≥ 0.85 and width ≤ 5c on the 15 test dates (Dec 6–26). `p1` side offset, `p2` side × tier, `p3` series × side, `p4` series × side × tier; `o2`, `o4` are the offsets |
| `pl910.jsonl` | 2,450 | Unique placed NBA player legs from `P4` (first copy per ticker + side) with as-of tier; includes Protected series |
| `a1_tier_cells.tsv` | 60 | Series × side × tier at mid 85c+ and 90c+: floor, series, side, tier, n, games, dates, hit %, mid %, hit − mid pp, game-clustered SE pp, Brier of mid |
| `k1_calibration_bands.tsv` | 18 | Price band × tier calibration |
| `b1_wf_summary.tsv` | 12 | Walk-forward Brier by subset: name, n, games, dates, hit, mid, Brier mid / p1 / p2 / p3 / p4, t(mid→p2) by date and by game, t(p1→p2), t(mid→p4), t(p3→p4) by date and by game. Positive t = the later model is better |
| `c1_cushion_and_dec26.tsv` | | Points legs: tier × cushion bins, Dec 26 forward day, star NO split |
| `f1_efficiency_and_matched.tsv` | | Efficiency tier buckets, efficiency walk-forward, cushion-matched regression |
| `r1_reconcile_lcno.tsv` | | LC_NO lead on legs common to `J1` and `p910` vs legs only in `p910` |
| `s1_seen_unseen.tsv` | | Points legs split by whether CLA-608 had already graded them |
| `v1_veto_selection_wf.tsv` | 10 | Veto-selection walk-forward on 90c+ legs: kept vs all, per-date paired t |
| `q1_reb_and_yes_tier_halves.tsv`, `q2_wf_cells.tsv` | | Rebound low-creator cell and YES floors by half, per-date pairing, per-cell walk-forward |
| `e1_placed_prot.tsv` | | Placed Protected YES by tier and ask band |
| `h1_dabble_tier.tsv` | | Dabble points/threes legs by tier |
| `t1_placed_boosters_load.tsv` | | Placed NBA total/spread/team-total legs by game creation load |
| `multiple_testing_ledger.jsonl` | 15 | 369 cells in 14 families |
| `cla910_creation_tier_shadow.py` | | Shadow writer + forward scorer, schema `cla910.nba07.tier_shadow.v1` (unexecuted) |

## Definitions (frozen before any CLA-910 outcome was tabulated)

- **Tier:** `H` if `sc36 >= 5.2`, `L` if `sc36 < 2.6`, else `M`. Cut points are the 33rd/67th percentiles of feature rows dated before Dec 3 (CLA-608).
- **Efficiency tier:** `ez = ((um − scm) + 0.014) / 0.11` (CLA-145 standardising constants); `Ehi` if `ez >= 0.5`, `Elo` if `ez <= −0.5`. `um` is the unassisted share of makes and `scm` the self-created share of misses, so a low value means the player misses self-created shots more than he makes them.
- **Cushion (points only):** `sd = 1.6 × sqrt(m20 + 1)` (CLA-145); NO `z = (k − 0.5 − m20)/sd`, YES `z = (m20 − k + 0.5)/sd`. Bins `<1, 1–1.5, 1.5–2, 2–3, 3+`.
- **Residual:** `y − mid`. **SE:** game-clustered (`group_by(.g)`, sum of centred residuals per game, root of the sum of squares over n). A cell where every leg hit has a meaningless SE.
- **Width guard:** legs with width over 5c are dropped everywhere (404 of 12,845).

## Programs

### P1 feature table
```
jq -c '{tok: (.tk|split("-")[2]), dt, sc36, scs, um, scm, a3sh, m20, min20, pl}' J1 | sort -u > S/tok910.jsonl
```

### P2 panel join (streams; feature rows must come first in the `cat`)
```
cat S/tok910.jsonl G781 | jq -c -n 'foreach inputs as $r ({T:{}, o:null}; if ($r|has("tok")) then .T[$r.tok] += [$r] | .o = null elif ($r.s == "nba" and $r.m != null) then (($r.l|split(":")[0]|split("-")) as $p | ($p[2]) as $tok | ((.T[$tok] // []) | map(select(.dt <= $r.d)) | sort_by(.dt) | last) as $f | .o = (if $f == null then {miss:1, l:$r.l} else {l:$r.l, ser:($p[0]|sub("KXNBA";"")), side:$r.side, k:(($r.thr // ($p[3]|tonumber))), g:$r.g, d:$r.d, y:$r.y, m:$r.m, w:$r.w, a:$r.a1, qa:$r.qa, V:$r.V, tok:$tok, fdt:$f.dt, sc36:$f.sc36, scs:$f.scs, um:$f.um, scm:$f.scm, a3sh:$f.a3sh, m20:$f.m20, min20:$f.min20, tier:(if $f.sc36 >= 5.2 then "H" elif $f.sc36 < 2.6 then "L" else "M" end)} end)) else .o = null end; .o | select(. != null))' > S/p910_all.jsonl
jq -c 'select(.miss != 1)' S/p910_all.jsonl > S/p910.jsonl
```

### P3 expanding-window walk-forward (3 burn-in dates; offset = Σ(y − mid)/(n + 200) on strictly earlier dates; clip to [0.5, 0.995])
```
jq -s -c 'def clip: if . < 0.5 then 0.5 elif . > 0.995 then 0.995 else . end; def off(k): group_by(k) | map({key: (.[0]|k), value: ((map(.y - .m)|add)/(length + 200))}) | from_entries; map(select(.w != null and .w <= 5 and .m >= 0.85)) as $A | ($A|map(.d)|unique) as $D | range(3; $D|length) as $i | $D[$i] as $d | ($A|map(select(.d < $d))) as $tr | ($tr|off(.side)) as $o1 | ($tr|off(.side + .tier)) as $o2 | ($tr|off(.ser + .side)) as $o3 | ($tr|off(.ser + .side + .tier)) as $o4 | $A[] | select(.d == $d) | {l, d, g, ser, side, tier, y, m, k, m20, sc36, ntr: ($tr|length), p1: ((.m + ($o1[.side] // 0))|clip), p2: ((.m + ($o2[.side + .tier] // 0))|clip), p3: ((.m + ($o3[.ser + .side] // 0))|clip), p4: ((.m + ($o4[.ser + .side + .tier] // 0))|clip), o2: ($o2[.side + .tier] // 0), o4: ($o4[.ser + .side + .tier] // 0)}' S/p910.jsonl > S/wf910.jsonl
```

### Shared helpers used by the table passes
```
def cz(f): (length) as $n | (map(.y - f)|add/$n) as $mu | (group_by(.g)|map(map(.y - f - $mu)|add)|map(.*.)|add|sqrt/$n) as $se | [($mu*1000|round/10), ($se*1000|round/10)];
def tt(f): (group_by(.d)|map(map(f)|add)) as $v | ($v|length) as $n | ($v|add/$n) as $mu | (($v|map((.-$mu)*(.-$mu))|add/($n-1))|sqrt) as $sd | ($mu/($sd/($n|sqrt))*100|round/100);
```
`tt` is the date-clustered t over per-date summed Brier gains; the game-clustered version swaps `.d` for `.g`. Veto-selection t (`v1`): per date, hit rate of kept legs minus hit rate of all legs, t over dates.

### Seen / unseen split (`s1`, `r1`)
`cat J1 S/p910.jsonl | jq -n 'reduce inputs as $r ({J:{}, P:[]}; if ($r|has("tk")) then .J[$r.tk + ":" + $r.sd] = … else .P += [$r] end) …'`; a points leg is **seen** if `J[.l]` exists. Unseen legs by date: Dec 22 = 83, Dec 23 = 387, Dec 25 = 109, Dec 26 = 207.

### Matched regression (`f1`, block G)
Within each cushion bin, demean the residual and the L indicator; `beta = Σ x e / Σ x²`; SE is game-clustered on `x (e − beta x)`.

## Golden values (re-run checks)

- `tok910.jsonl` 974 rows, 216 tokens, 15 dates. `p910_all` 15,094 rows, 2,249 with `miss`. `wf910` 5,343 rows, 2,890 at mid ≥ 0.90.
- Outcome agreement between `J1` and `p910` on common points legs: 2,530 of 2,530. Mean |last mid − tip−30 mid| on those legs: 0.2c.
- `all90` walk-forward row: Brier mid 0.05824, side × tier 0.05846, t −2.06 by date.
- L-tier points NO, all prices: seen 620 legs +2.8 ± 1.3; unseen 210 legs −6.8 ± 3.4.
- L-tier REB 90c+: 317 legs, 96.8% hit vs 92.8 mid.

## Traps met

- A backtick inside a `grep` pattern sends the call to approval. Keep backticks out of shell arguments.
- `map(.y)|add, (…)` binds as `map(.y) | (add, …)`; write `(map(.y)|add), (…)`.
- `date` showed 9 minutes elapsed when the work felt like 35; the turn cap is the real constraint.
- Several older extracts named in memory notes (`legs145`, `feat145`, `legs423`, `feat144`) are no longer on disk; `J1`–`J4` in `CLA-608_scripts/` are the surviving feature carriers.
