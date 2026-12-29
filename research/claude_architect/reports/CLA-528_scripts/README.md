# CLA-528 scripts — cross-sport transfer of offensive-zone start % (catalog NHL-09)

Every program below ran as an inline single-line `jq` command from `/workspace/master-betting` on December 28, 2026 between 01:05 and 01:15 PT. Python was refused in this runner (`python3 -c` needs approval), so the Python in the report (Section 8) is an unexecuted port. Nothing here reads a SQLite database.

## Files

| File | Rows | What it is |
|---|---:|---|
| `fp_nfl.jsonl` | 178 (16 sealed Dec 27 rows are dropped in every later stage) | NFL team-games from `data/raw/grading/espn_nfl_*.json` (89 games, Oct 22 – Dec 27 PT). Per offense: drives, mean yards-to-go at drive start (`fp`), share of drives starting at the opponent 50 or closer (`oz`), share starting inside own 20 (`dz`), scoring and TD drives, final points, DraftKings spread (team view) and total from `pickcenter[0]` |
| `fp_cfb.jsonl` | 628 | Same fields for NCAAF from `data/raw/cfb/summary/4*[0-9].json` (314 games, Oct 27 – Dec 26 PT) |
| `asof528.jsonl` | 790 | Both leagues, Dec 26 and earlier only. Adds the implied team total `itt = tot/2 − sp/2` and strictly prior-date (d < game date) shrunk features: `a_fp_off` (own offense prior start), `a_fp_def` (prior start of offenses that faced tonight's opponent), `o_fp_off`, `o_fp_def` (the mirror for the opponent's offense), `a_oz_*`, sample counts `n_off`, `n_def`. Shrinkage: 2 pseudo-games at the league mean; features are centred on the league mean (yards; negative = shorter field = better) |
| `nfl_legs528.jsonl` | 860 | Placed NFL ticket-legs from `CLA-453_scripts/legs453.jsonl` joined to the player's team row (`x = a_fp_off + a_fp_def`) and the game row. Only 13 team-games join with a price, because the ESPN NFL files skip Dec 13–15 and Dec 19–21 |

## Conventions and traps

- ESPN `drives.previous[].start.yardLine` is measured from the **home** team's goal line. Yards-to-go for the home offense is `100 − yardLine`; for the away offense it is `yardLine`. Checked on two games against the `start.text` field ("NE 31" for the away NE offense has yardLine 69).
- `pickcenter[0].spread` is the home spread (negative = home favoured). Check: mean of `(pts − opts) × sp` is negative in both leagues (−60 NFL, −146 NCAAF).
- ESPN PT date = game UTC time minus 8 h. Sixteen NFL rows (Dec 27 PT, week 17 Sunday) are sealed and dropped.
- Kalshi team codes differ from ESPN for JAX (JAC) and WSH (WAS). Kalshi game tokens are 2- or 3-letter codes concatenated, so the join tries all four prefix/suffix lengths and checks both orders.
- Comparisons in `select` were written `51 > .tg` rather than `.tg <= 50`: the spaced `<=` form was refused by the runner.
- jq: a `def corr(xs; ys)` with filter arguments fails inside `map` over indices ("Cannot iterate over number"); use `def corr($xs; $ys)`.

## Programs (as run)

Build NFL extract (the NCAAF build is identical with `cat data/raw/cfb/summary/4*[0-9].json`, `lg: "NCAAF"` and output `fp_cfb.jsonl`):

```
cat data/raw/grading/espn_nfl_*.json | jq -c '(.header.competitions[0]) as $c | ($c.date[0:16] + ":00Z" | fromdateiso8601 - 28800 | todate[0:10]) as $d | ($c.competitors | map({key: .homeAway, value: {ab: .team.abbreviation, sc: (.score|tonumber? // null)}}) | from_entries) as $t | (.pickcenter[0] // {}) as $p | [.drives.previous[]? | select(.start.yardLine != null) | {tm: .team.abbreviation, tg: (if .team.abbreviation == $t.home.ab then 100 - .start.yardLine else .start.yardLine end), sc: (.isScore == true), td: (.result == "TD")}] as $D | ["home","away"][] as $s | (if $s == "home" then "away" else "home" end) as $o | ($D | map(select(.tm == $t[$s].ab))) as $X | select(($X|length) > 3) | {lg: "NFL", gid: $c.id, d: $d, tm: $t[$s].ab, op: $t[$o].ab, home: (if $s == "home" then 1 else 0 end), pts: $t[$s].sc, opts: $t[$o].sc, sp: (if $p.spread == null then null elif $s == "home" then $p.spread else (0 - $p.spread) end), tot: $p.overUnder, nd: ($X|length), fp: (($X|map(.tg)|add) / ($X|length)), oz: (($X|map(select(51 > .tg))|length) / ($X|length)), dz: (($X|map(select(.tg > 79))|length) / ($X|length)), nsc: ($X|map(select(.sc))|length), ntd: ($X|map(select(.td))|length)}' > research/claude_architect/reports/CLA-528_scripts/fp_nfl.jsonl
```

As-of features:

```
cat research/claude_architect/reports/CLA-528_scripts/fp_nfl.jsonl research/claude_architect/reports/CLA-528_scripts/fp_cfb.jsonl | jq -s -c 'map(select("2026-12-27" > .d)) | group_by(.lg)[] | . as $A | ((map(.fp)|add)/length) as $LF | ((map(.oz)|add)/length) as $LO | $A[] | . as $r | ($A | map(select(.tm == $r.tm and $r.d > .d))) as $P | ($A | map(select(.op == $r.op and $r.d > .d))) as $Q | ($A | map(select(.tm == $r.op and $r.d > .d))) as $PO | ($A | map(select(.op == $r.tm and $r.d > .d))) as $QO | $r + {itt: ((.tot / 2) - (.sp / 2)), n_off: ($P|length), n_def: ($Q|length), a_fp_off: ((($P|map(.fp)|add // 0) + 2 * $LF) / (($P|length) + 2) - $LF), a_fp_def: ((($Q|map(.fp)|add // 0) + 2 * $LF) / (($Q|length) + 2) - $LF), a_oz_off: ((($P|map(.oz)|add // 0) + 2 * $LO) / (($P|length) + 2) - $LO), a_oz_def: ((($Q|map(.oz)|add // 0) + 2 * $LO) / (($Q|length) + 2) - $LO), o_fp_off: ((($PO|map(.fp)|add // 0) + 2 * $LF) / (($PO|length) + 2) - $LF), o_fp_def: ((($QO|map(.fp)|add // 0) + 2 * $LF) / (($QO|length) + 2) - $LF), raw_off: (if ($P|length) > 0 then ($P|map(.fp)|add)/($P|length) else null end)}' > research/claude_architect/reports/CLA-528_scripts/asof528.jsonl
```

The analysis passes (persistence/mechanism/residual OLS with HC0 errors; team-total walk-forward with a normal tail model; game-level tail table and walk-forward; stability splits; the placed-leg join and its summary; the MLB one-day base-state table) are pasted verbatim in the report, Appendix A, in the order they ran.
