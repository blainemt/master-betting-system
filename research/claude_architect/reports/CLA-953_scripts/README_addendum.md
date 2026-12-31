# CLA-953 scripts: addendum (passes run after the packaging fork started)

Two passes were run by the main thread after `README.md` was written. Both read `wide.jsonl` and were run inline with `jq -s -c '<body>' wide.jsonl`.

## B10. Ask-drift selection check → `b10_ask_drift_selection.json`

Why: choosing legs on a high 6h ask can manufacture a falling ask. The pass repeats the 6h-to-late ask move under three selections: on the 6h quote (`forward_sel`), on the late quote (`reverse_sel`), and on the average of the two quotes (`symmetric_sel`).

```
def r4: . * 10000 | round / 10000; def cse(f; k): length as $N | ((map(f) | add) / $N) as $mu | (group_by(k) | map((map(f) | add) - length * $mu)) as $cl | ($cl | length) as $D | if $D < 2 then null else (((($D / ($D - 1)) * ($cl | map(. * .) | add)) | sqrt) / $N | r4) end; def st: {n: length, da: ((map(.da) | add) / length | r4), da_se: cse(.da; .d), db: ((map(.db) | add) / length | r4), dm: ((map((.da + .db) / 2) | add) / length | r4), dm_se: cse((.da + .db) / 2; .d), w6: ((map(.w3) | add) / length | r4), w0: ((map(.w0) | add) / length | r4), neg: (group_by(.d) | map(select((map(.da) | add) < 0)) | length), dates: (map(.d) | unique | length)}; map(select(.d < "2026-12-30" and .q[3] != null and .q[0] != null) | {d, g, cls, sg: (if .sp == "ncaab" then "CBB" else (.sp | ascii_upcase) end), a0: .q[0].a, a3: .q[3].a, da: (.q[0].a - .q[3].a), db: (.q[0].b - .q[3].b), w0: (.q[0].a - .q[0].b), w3: (.q[3].a - .q[3].b), m0: ((.q[0].a + .q[0].b) / 2), m3: ((.q[3].a + .q[3].b) / 2)}) as $R | {forward_sel: ($R | map(select(.a3 >= 0.9 and .w3 < 0.0501)) | [({sg: "ALL"} + st)] + (group_by(.sg) | map({sg: .[0].sg} + st))), reverse_sel: ($R | map(select(.a0 >= 0.9 and .w0 < 0.0501)) | [({sg: "ALL"} + st)] + (group_by(.sg) | map({sg: .[0].sg} + st))), symmetric_sel: ($R | map(select((.m0 + .m3) / 2 >= 0.9 and (.w0 + .w3) / 2 < 0.0501)) | [({sg: "ALL"} + st)] + (group_by(.sg) | map({sg: .[0].sg} + st)))}
```

Fields per row: `n` legs, `da` ask move, `da_se` date-clustered SE, `db` bid move, `dm` mid move, `w6`/`w0` width at 6h and at the late reading, `neg` dates with a lower ask, `dates`.

Golden values (ask move, SE, dates lower / dates):

| Group | forward | reverse | symmetric |
|---|---|---|---|
| ALL | −0.0029 (0.0005), 21/24 | −0.0031 (0.0013), 16/24 | −0.0025 (0.0006), 19/24 |
| CBB | −0.0035 (0.0005), 19/21 | −0.0062 (0.0014), 19/21 | −0.0040 (0.0006), 19/21 |
| NBA | −0.0013 (0.0008), 11/17 | +0.0024 (0.0009), 6/17 | +0.0004 (0.0009), 8/17 |
| NHL | −0.0083 (0.0013), 14/15 | −0.0075 (0.0015), 14/15 | −0.0080 (0.0016), 14/15 |

Result: the fall holds for NHL NO points and NCAAB lines and not for NBA props. Shadow S953-1 was narrowed accordingly.

## B11. NCAAB spread YES at 96–99c, by half, plus unseen count (shadow S953-3)

```
def r1: . * 1000 | round / 10; map(select(.d < "2026-12-30" and .cls == "CBB_SPR" and .sd == "yes" and .q[0] != null and .q[0].a >= 0.9549 and (.q[0].a - .q[0].b) < 0.0501) | {d, g, y, a: .q[0].a, m: ((.q[0].a + .q[0].b) / 2)}) | {seen_by_half: (map(select(.y != null)) | group_by(.d < "2026-12-15") | map({half: (if .[0].d < "2026-12-15" then "Dec3-14" else "Dec15-26" end), n: length, games: (map(.g) | unique | length), days: (map(.d) | unique | length), mid: ((map(.m) | add) / length | r1), ask: ((map(.a) | add) / length | r1), misses: (length - (map(.y) | add)), exp_miss_mid: ((map(1 - .m) | add) * 10 | round / 10), exp_miss_ask: ((map(1 - .a) | add) * 10 | round / 10)})), unseen: (map(select(.d > "2026-12-26")) | {n: length, games: (map(.g) | unique | length), days: (map(.d) | unique), mid: ((map(.m) | add) / length | r1), ask: ((map(.a) | add) / length | r1), exp_miss_mid: ((map(1 - .m) | add) * 10 | round / 10), exp_miss_ask: ((map(1 - .a) | add) * 10 | round / 10)})}
```

Golden values: Dec 3–14: 106 legs, 72 games, 0 misses (3.5 expected at the mid, 2.3 at the ask). Dec 15–26: 120 legs, 71 games, 2 misses (3.8 and 2.7 expected). Unseen Dec 28–29: 66 legs, 38 games, mid 97.1, ask 98.0, 1.9 misses expected at the mid and 1.3 at the ask. No unseen outcome was read.

Sealed forecast for S953-3 (adds to `sealed_forecast_dec27_29.json`): 66 legs; the lead is supported only if misses are 0 or 1 and a later window of at least 200 such legs stays under its ask-implied miss count. Nothing is promoted on 66 legs.

## Look count

The ledger's total line of 247 was written before these passes. With B10 (8 new cells) and B11 (2) the pass took 257 looks; the two-sided Bonferroni bar is z 3.73.

## Trap added

A clustered SE collapses in a cell with five or fewer misses (NCAAB spread YES 96–99c printed z 4.0 on 2 misses). Quote an exact Poisson or binomial tail for such cells.
