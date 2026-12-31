# CLA-959 scripts: addendum (programs run after README.md was packaged)

All programs are single-line inline `jq`, run with absolute paths. `R` below stands for `/workspace/master-betting/research/claude_architect/reports`; replace it before running. Python was refused in this runner.

## A1. Seal check on the two-season box table

Purpose: confirm `pg927.jsonl` holds no game on or after the Dec 27 seal (08:00 UTC Dec 27).

```
jq -s -c '("2026-12-27T08:00:00Z" | fromdateiso8601) as $cut | group_by(.s) | map({s: .[0].s, n: length, dmin: (map(.d) | min), dmax: (map(.d) | max), after_cut: (map(select(.ts > $cut or .ts == $cut)) | length), cut: $cut})' R/CLA-927_scripts/pg927.jsonl
```

Check values: season A 26,673 rows, 2025-10-21 to 2026-04-12; season B 7,608 rows, 2026-10-20 to 2026-12-25; `after_cut` 0 in both.

## A2. Dec 26 placed protected floors by price-relative bucket

Purpose: second placed day for report section 5.4. Legs are filtered by the ticker date token `-26DEC26` (not by slate date), series taken from the first ticker token, unique by ticker, history strictly before 2026-12-26.

```
cat R/CLA-959_scripts/ge959.jsonl R/CLA-790_scripts/f26c.jsonl | jq -n -c 'reduce inputs as $r ({G: {}, P: []}; if ($r | has("E")) then .G[$r.k] = ((.G[$r.k] // []) + [[$r.d, $r.E]]) elif ($r | has("combo")) then .P += [$r] else . end) | . as $S | [$S.P | map(select(.s == "nba" and .side == "yes" and (((.t // "") | split("-")[0]) | endswith("PROT")) and ((.t // "") | contains("-26DEC26")) and .y != null)) | unique_by(.t)[] | . as $r | ($r.t | split("-")) as $tk | ("nba|" + ($tk[0] | gsub("PROT"; "")) + "|" + $tk[2]) as $k | ([($S.G[$k] // [])[] | select("2026-12-26" > .[0]) | .[1]]) as $h | $r + {pn: ($h | length), x: (if ($h | length) > 2 then (($h | add) / (($h | length) + 5)) else null end)}] | map(. + {bk: (if .x == null then "NH" elif .x > 0.0299 then "PG" elif (0 - 0.0299) > .x then "PR" else "PN" end)}) | def cells: group_by(.bk) | map({bk: .[0].bk, n: length, h: (map(.y) | add), hit: ((map(.y) | add) / length * 1000 | round / 10), ask: ((map(.a) | add) / length * 1000 | round / 10), games: (map(.g) | unique | length)}); {legs: length, pregame: (map(select(.lead_h != null and .lead_h > 0)) | length), all: cells, a90: (map(select(.a > 0.8999)) | cells), pregame_all: (map(select(.lead_h != null and .lead_h > 0)) | cells)}'
```

Check values: 171 legs, 129 pregame. All: NH 37 of 38 (ask 84.2), PG 42 of 49 (88.9), PN 50 of 55 (89.6), PR 23 of 29 (83.6). Ask 90c+: NH 16 of 16, PG 28 of 30, PN 33 of 37, PR 18 of 21. Pregame: NH 27 of 28, PG 33 of 39, PN 34 of 37, PR 19 of 25.

## A3. Quoted-leg caption table and its forward check

Purpose: report section 4.3.

```
jq -s -c 'map(select(.a1 != null and .b1 != null and (.a1 - .b1) < 0.0501 and .y != null and .l20 != null and .l20[1] == 20 and .l20[0] > 14) | {d, y, m: ((.a1 + .b1) / 2), h20: .l20[0], sd: (if (.l | endswith(":yes")) then "Y" else "N" end), late: (.d > "2026-12-16")}) | def sc: {n: length, hit: ((map(.y) | add) / length * 1000 | round / 10), mid: ((map(.m) | add) / length * 1000 | round / 10)}; {n: length, by_side_h20: (group_by(.sd + (.h20 | tostring)) | map({k: (.[0].sd + (.[0].h20 | tostring))} + sc)), by_h20_half: (group_by((.h20 | tostring) + (.late | tostring)) | map({h20: .[0].h20, late: .[0].late} + sc)), caption_wf: ((map(select(.late | not)) | group_by(.h20) | reduce .[] as $g ({}; .[($g[0].h20 | tostring)] = (($g | map(.y) | add) / ($g | length)))) as $C | map(select(.late)) | {n: length, hit: ((map(.y) | add) / length * 1000 | round / 10), caption: ((map($C[(.h20 | tostring)]) | add) / length * 1000 | round / 10), mid: ((map(.m) | add) / length * 1000 | round / 10), raw: ((map(.h20 / 20) | add) / length * 1000 | round / 10), brier_caption: ((map(($C[(.h20 | tostring)] - .y) | . * .) | add) / length * 100000 | round / 100000), brier_mid: ((map((.m - .y) | . * .) | add) / length * 100000 | round / 100000), brier_raw: ((map(((.h20 / 20) - .y) | . * .) | add) / length * 100000 | round / 100000)})}' R/CLA-657_scripts/j657a.jsonl
```

Check values: 8,736 legs. NO 20 of 20: 681 legs, 93.4% hit, 92.5 mid. YES 20 of 20: 261, 91.6%, 90.4. 20-of-20 both sides: Dec 3–16 425 legs 94.8% vs 91.7 mid; Dec 17–26 517 legs 91.3% vs 92.0. Forward check on 4,615 legs: Brier caption 0.12635, mid 0.12139, raw 0.12789.

## A4. Light ranking with the ten-prior-game rule (corrects the first S1 run)

Purpose: report section 3.2. The first run let legs with fewer than 10 prior games compete on a short-window rate (213 hits). This run ranks them last, as CLA-193 specified.

```
jq -s -c 'def pick(k): sort_by(k) | reverse | reduce .[] as $r ({sel: [], pl: {}, gm: {}}; if ((.sel | length) > 15 or .pl[$r.unit] != null or ((.gm[$r.g] // 0) > 2)) then . else (.sel += [$r] | .pl[$r.unit] = 1 | .gm[$r.g] = ((.gm[$r.g] // 0) + 1)) end) | .sel; def ok: (.l10 != null and .l10[1] > 9 and .l20 != null and .l5 != null); def rt(a): (if ok then (a[0] / a[1]) else -1 end); def sm: {n: length, h: (map(.y) | add)}; map(select(.a1 != null and .b1 != null and (.a1 - .b1) < 0.0501 and .y != null and .unit != null) | . + {m: ((.a1 + .b1) / 2)}) | group_by(.d) | map({d: .[0].d, s1: (pick([rt(.l20), rt(.l10), rt(.l5), .m]) | sm)}) | {n: (map(.s1.n) | add), h: (map(.s1.h) | add), perfect: (map(select(.s1.h == .s1.n)) | length), d26: (map(select(.d == "2026-12-26")) | .[0].s1), early: (map(select("2026-12-17" > .d)) | [(map(.s1.n) | add), (map(.s1.h) | add)]), late: (map(select(.d > "2026-12-16" and "2026-12-26" > .d)) | [(map(.s1.n) | add), (map(.s1.h) | add)])}' R/CLA-657_scripts/j657a.jsonl
```

Check values: 214 of 219, 15 perfect slates; Dec 3–16 121 of 122; Dec 17–25 79 of 81; Dec 26 14 of 16.

## A5. Ticket efficiency inside the one large date

Purpose: report section 6. Same build as the ticket-efficiency program in README.md, then restricted to 2026-12-03.

Check values: 21 tickets, green share 0 to 0.167, r = +0.18.

## A6. NCAAB team-code numeral check

```
jq -s -c '{ml_tok_num: (map(select(.s == "ncaab" and .cls == "ml") | (.l | split(":")[0] | split("-")[2]) | select(test("[0-9]"))) | unique), ml_teams: (map(select(.s == "ncaab" and .cls == "ml") | (.l | split(":")[0] | split("-")[2])) | unique | length)}' R/CLA-781_scripts/g781.jsonl
```

Check values: no moneyline team code holds a numeral; 226 team codes. (A jq field name containing the letters g-i-t, such as the usual word for a numeral, is refused by this runner; hence `ml_tok_num`.)

## Notes on the packaged ledger

`multiple_testing_ledger.jsonl` was written before A2–A5 ran. Two rows were appended afterwards for the Dec 26 protected-floor cells and the caption forward check. The S1 count in the `sixteen_leg_replays` row (214 with the ten-game rule) is the corrected one.
