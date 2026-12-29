# CLA-194 scripts and extracts

Written 2026-12-27. Every number in the CLA-194 report came from single-line inline `jq` programs (Python and DuckDB were refused in this runner). No database and no parquet file was read. `R` stands for `/workspace/master-betting/research/claude_architect/reports`; write paths out in full when pasting, because the runner refuses shell variables. Programs contain no apostrophes, so each can be wrapped in single quotes.

## Files

| File | Rows | Content |
|---|---:|---|
| `ncaab_bk_ref.json` | 1 object | From `R/CLA-044_scripts/analysis_2027.jsonl`: `g` = per-game DraftKings lines by ESPN id (`sp` close home spread, `ou` close total, `spo`/`too` opens, `ph`/`pho` proportional home win probability at close/open); `em`, `et`, `emo`, `eto` = sorted residuals (home margin + spread, total − line; close and open) of lined games played before 2026-12-03; `ntrain` |
| `ncaab_bk.jsonl` | 13,094 | NCAAB tracker legs (Dec 3–26) joined to those lines: `l, c` (`ml`, `spr`, `tot`), `sd, d, g, th, o` (team orientation `h`/`a`/`t`), `y, a, b, mid, w, cp, fa, fmid, hz` (hours from last quote to tip), `pbc` book-implied probability of our side from the close, `pbo` from the open |
| `cla194_sharp_recipe_shadow.py` | — | Shadow sidecar prototype (report section 10). **Never executed.** First test: `python3 cla194_sharp_recipe_shadow.py --selftest` must print `selftest ok` |

Inputs reused from other briefs (not copied): `R/CLA-185_scripts/featx.jsonl` (32,368 graded tracker legs with first and last quote, `amin`), `R/CLA-185_scripts/placed.jsonl` (ticket-leg table with stakes; its last line is a bare number, so filter `type == "object"`), `R/CLA-103_scripts/panel_plc.jsonl` (7,676 priced placed legs), `R/CLA-088_scripts/legs_u.jsonl` (Dabble graded legs).

## Shared definitions

```
def r4: (. * 10000 | round) / 10000; def r5: (. * 100000 | round) / 100000; def sq: . * .;
def gap(f): length as $n | (map(.y - f) | add / $n) as $r | (group_by(.d) | map(map(.y - f - $r) | add)) as $s | ($s | length) as $D | [($r * 100 | r4), (if $D > 1 then ((($s | map(. * .) | add) * $D / ($D - 1) | sqrt) / $n * 100 | r4) else null end)];
def dbr(f; g): length as $n | (map(((.y - f) | sq) - ((.y - g) | sq)) | add / $n) as $r | (group_by(.d) | map(map(((.y - f) | sq) - ((.y - g) | sq) - $r) | add)) as $s | ($s | length) as $D | [($r | r5), (if $D > 1 then ((($s | map(. * .) | add) * $D / ($D - 1) | sqrt) / $n | r5) else null end)];
def dif($x; fl; r): ($x | map(select(fl))) as $a | ($x | map(select(fl | not))) as $b | (($a | map(r) | add) / ($a | length)) as $m1 | (($b | map(r) | add) / ($b | length)) as $m0 | ($a | length) as $n1 | ($b | length) as $n0 | ($x | group_by(.d) | map(map(if fl then ((r) - $m1) / $n1 else (0 - ((r) - $m0)) / $n0 end) | add)) as $T | ($T | length) as $D | [$n1, $n0, ($m1 | r4), ($m0 | r4), (($m1 - $m0) * 100 | r4), (((($T | map(. * .) | add) * $D / ($D - 1)) | sqrt) * 100 | r4)];
```

`gap(f)` = `[hit minus mean f in pp, date-clustered SE in pp]`. `dbr(f; g)` = paired Brier difference `f − g` with date-clustered SE. `dif` = flagged-minus-unflagged contrast `[n flagged, n other, mean flagged, mean other, difference in pp, SE in pp]`.

## P1. Price band by side and class (report 4.1, 7)

`jq -s -r` on `featx.jsonl`:

```
<defs> def band: if .a < 0.1 then "00-10" elif .a < 0.3 then "10-30" elif .a < 0.5 then "30-50" elif .a < 0.7 then "50-70" elif .a < 0.9 then "70-90" elif .a < 0.95 then "90-95" else "95+" end; def row: [length, (map(.d) | unique | length), (map(.y) | add / length | r4), (map(.a) | add / length | r4), (map(.mid) | add / length | r4)] + gap(.a) + gap(.mid); (["ALL_anywidth"] + row | @tsv), (map(select(.w <= 0.0501)) as $T | (["ALL"] + ($T | row) | @tsv), ($T | group_by(band)[] | ([(.[0] | band)] + row | @tsv)), ($T | group_by(.sd + "|" + band)[] | ([(.[0] | (.sd + "|" + band))] + row | @tsv)), ($T | group_by(.s + "|" + .c + "|" + .sd + "|" + band)[] | select(length >= 40) | ([(.[0] | (.s + "|" + .c + "|" + .sd + "|" + band))] + row | @tsv)))
```

Check: `ALL` 30,273 legs, 22 dates, hit 0.8352, ask 0.8401, mid 0.8306; `50-70` 2,533 legs, hit 0.6230, ask 0.6273.

## P2. Opposite-side longshot taker (report 4.3)

```
<defs> def b2: if .a < 0.05 then "00-05" elif .a < 0.1 then "05-10" elif .a < 0.3 then "10-30" elif .a < 0.5 then "30-50" else "50+" end; def row: [length, (map(.d) | unique | length), (map(.y) | add / length | r4), (map(.a) | add / length | r4), (map(.mid) | add / length | r4)] + gap(.a) + gap(.mid) + [(((map(.y) | add) - (map(.a) | add)) / (map(.a) | add) * 100 | r4)]; map(select(.w <= 0.0501 and .b > 0) | {d, y: (1 - .y), osd: (if .sd == "yes" then "no" else "yes" end), a: (1 - .b), mid: (1 - .mid), s, c}) | (group_by(b2)[] | ([(.[0] | b2)] + row | @tsv)), (group_by(.osd + "|" + b2)[] | ([(.[0] | (.osd + "|" + b2))] + row | @tsv))
```

Check: `05-10` 7,232 rows, hit 0.0640, price 0.0766, return −16.43%.

## P3. Walk-forward band and side shifts against the mid (report 4.4)

Row mapping `. + {p0: .mid, alt: .a, ks: ["P", ("B|" + band), ("S|" + .sd), ("BS|" + band + "|" + .sd), ("BSC|" + band + "|" + .sd + "|" + .s + "|" + .c)]}` on tight legs, then the `wf` function of `R/CLA-185_scripts/README.md` with the clip changed to `[0.005, 0.995]` (shift per key = `sum(y − mid) / (n + 200)` over strictly earlier dates; first five dates train only). Score `((.y - .p[j]) | sq) - ((.y - .p[0]) | sq)` with the date-clustered `cl`.

Check: 23,407 test legs, 17 dates, Brier mid 0.12640; 7,563 at mid 0.90+, Brier 0.05380.

## P4. Shadow maker-fill replay (report 5)

`jq -s -r` on `featx.jsonl`. Row mapping:

```
map(select(.fmid != null and .fa != null) | (2 * .fmid - .fa) as $fb | (if ($fb + 0.0101) < (.fa - 0.0001) then ($fb + 0.01) else $fb end) as $r | . + {fb: $fb, r: $r, fill: (.amin <= ($r + 0.0001)), fw: (.fa - $fb)}) | map(select(.fw <= 0.0501 and .fa >= 0.9))
```

then per group: fill rate; filled `hit`, mean `r`, `gap(.r)`; unfilled `gap(.fa)`, `gap(.a)`; all `gap(.fa)`, `gap(.a)`, `gap(.mid)`; value per attempted leg = `sum over filled (y − r) / n` (rest only) and `(sum filled (y − r) + sum unfilled (y − a)) / n` (rest, then take the remainder at the last ask). Contrast: `dif($U; .fill; .y)`.

Check: 5,623 legs, 1,628 filled (0.2895), filled hit 0.9140 at rest price 0.9187, unfilled hit 0.9324, contrast −1.84 pp (SE 0.76).

## P5. Build the NCAAB book join (report 6)

```
jq -s -c '(map(select(.lined == true and .spread != null and .ou != null and .sh != null and .ph_prop != null))) as $L | {g: (reduce $L[] as $r ({}; .[$r.id] = {sp: $r.spread, ou: $r.ou, spo: $r.sp_h_open, too: $r.tot_open, ph: $r.ph_prop, pho: $r.ph_open, day: $r.day})), ntrain: ($L | map(select(.day < "2026-12-03")) | length), em: ($L | map(select(.day < "2026-12-03") | (.mh + .spread)) | sort), et: ($L | map(select(.day < "2026-12-03") | (.tot - .ou)) | sort), emo: ($L | map(select(.day < "2026-12-03" and .sp_h_open != null) | (.mh + .sp_h_open)) | sort), eto: ($L | map(select(.day < "2026-12-03" and .tot_open != null) | (.tot - .tot_open)) | sort)}' R/CLA-044_scripts/analysis_2027.jsonl > R/CLA-194_scripts/ncaab_bk_ref.json
```

```
cat R/CLA-194_scripts/ncaab_bk_ref.json R/CLA-185_scripts/featx.jsonl | jq -c -n 'def cdf($arr; $x): ($arr | bsearch($x)) as $i | (if $i < 0 then (0 - $i - 1) else $i end) / ($arr | length); def ch($arr; $x): (cdf($arr; $x - 0.01) + cdf($arr; $x + 0.01)) / 2; input as $R | inputs | select(.s == "ncaab") | . as $r | ($R.g[$r.g]) as $G | select($G != null) | ($r.l | split(":")[0] | split("-")) as $p | ($p[1][7:]) as $gm | ($p[2] | gsub("[0-9.]"; "")) as $tm | (if $r.c == "tot" then "t" elif ($gm | endswith($tm)) and (($gm | startswith($tm)) | not) then "h" elif ($gm | startswith($tm)) and (($gm | endswith($tm)) | not) then "a" else null end) as $o | select($o != null) | (if $r.c == "ml" then (if $o == "h" then $G.ph else 1 - $G.ph end) elif $r.c == "spr" then (if $o == "h" then (1 - ch($R.em; $r.th + $G.sp)) else ch($R.em; $G.sp - $r.th) end) else (1 - ch($R.et; $r.th - $G.ou)) end) as $pyc | (if $r.c == "ml" then (if $G.pho == null then null elif $o == "h" then $G.pho else 1 - $G.pho end) elif $r.c == "spr" then (if $G.spo == null then null elif $o == "h" then (1 - ch($R.emo; $r.th + $G.spo)) else ch($R.emo; $G.spo - $r.th) end) else (if $G.too == null then null else (1 - ch($R.eto; $r.th - $G.too)) end) end) as $pyo | {l: $r.l, c: $r.c, sd: $r.sd, d: $r.d, g: $r.g, th: $r.th, o: $o, y: $r.y, a: $r.a, b: $r.b, mid: $r.mid, w: $r.w, cp: $r.cp, fa: $r.fa, fmid: $r.fmid, hz: $r.hz, pbc: (if $r.sd == "yes" then $pyc else 1 - $pyc end), pbo: (if $pyo == null then null elif $r.sd == "yes" then $pyo else 1 - $pyo end)}' > R/CLA-194_scripts/ncaab_bk.jsonl
```

Kalshi game strings are away-then-home; the team code in the ticker decides the orientation. Check: 13,094 rows (ml 423, spr 5,834, tot 6,837), 20 dates, 49 rows with |book − mid| above 0.25.

## P6. Book-gap buckets, Brier and agreement gate (report 6.2–6.4)

Bucket function `def eb(f): if f < (0 - 0.03) then "a_below_-3" elif f < 0 then "b_-3_to_0" elif f <= 0.03 then "c_0_to_3" else "d_above_3" end;` applied to `.pbc - .a` and `.pbo - .a` on tight legs; row = `n, dates, hit, ask, mid, book, gap(.a), gap(.mid), gap(book)`. Brier: `dbr(.pbc; .mid)`, `dbr(.pbo; .mid)`, `dbr(.cp; .mid)`, `dbr(min(mid, book); .mid)`. Gate: `dif($M; .pbc >= 0.9; .y - .mid)` on tight legs with mid 0.90+, and the same split on `.hz <= 1`.

Check: tight 12,145; close gap above 3 pp: 373 legs, hit 0.6997, ask 0.7098, book 0.7696. Brier mid 0.11851; book close minus mid +0.00098 (SE 0.00044).

## P7. Walk-forward blend of mid and book (report 6.3)

```
def clp: if . > 0.995 then 0.995 elif . < 0.005 then 0.005 else . end; def wfb: group_by(.d) | sort_by(.[0].d) | [foreach .[] as $G ({sxy: 0, sxx: 0, i: 0, out: []}; (if .sxx > 0 then (.sxy / .sxx) else 0 end) as $lam | .out = [$G[] | . + {pl: ((.mid + $lam * (.pb - .mid)) | clp), lam: $lam}] | .sxy += ($G | map((.pb - .mid) * (.y - .mid)) | add) | .sxx += ($G | map((.pb - .mid) | sq) | add) | .i += 1; if .i > 5 then .out[] else empty end)];
```

Rows carry `pb` = `pbc` or `pbo`. Check: 8,594 test legs on 15 dates; close-based weight ends at 0.047; Brier change +0.00006 (SE 0.00003).

## P8. Stake buckets (report 8) and Dabble (report 9)

- Stakes: `placed.jsonl`, `select(type == "object" and .tag != null and .stake != null)`, group by `tk`; ticket win = every leg `y == 1`; keep tickets with all legs in `nba, nfl, nhl, cbb, cfb, mlb`, all graded, `price > 0`. Check: 300 tickets, $1,030.16 staked, 8 wins, sum of ticket prices 11.14.
- Dabble: `legs_u.jsonl`, graded, six core leagues, `imp = 1 / dec`; edge buckets on `pf − imp` with the same `eb`. Check: 605 legs with both, hit 0.6860; edge above 3 pp: 86 legs, 14 dates, hit 0.5116, implied 0.5922, model 0.6570.

## Traps

- `featx.jsonl` `amin` is the minimum pre-tip ask including the first row; a fill needs `amin <= rest price`, and the rest price is always below the first ask, so the first row never triggers one.
- The tracker writes a row only when a quote changes, so the replay sees a fill only when the *quoted ask* falls to the rest price. Fills from sellers hitting the bid without a quote change are missed: the fill rate is a lower bound and the filled set is the most adverse part.
- The DraftKings close is later than most last Kalshi quotes (median gap one hour). Any close-based result is an upper bound; the agreement gate gained only on legs quoted more than an hour before tip.
- NCAAB legs are the only tracked class with a joinable sportsbook line, and the pre-bet audit bans NCAAB on Kalshi tickets, so the book-gap result does not transfer to placed legs without a prop-price source.
- `placed.jsonl` ticket `price` is missing on 251 of 551 core tickets; the stake table covers the 300 that have it.
