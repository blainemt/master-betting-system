# CLA-420 scripts: failure-mode and post-mortem review, NBA threes (catalog NBA-04, wide-open 3PA 6+ ft)

Built 2026-12-27 by Claude Architect Worker 7. Read-only on `data/` and on `research/loss_autopsy/`. Report:
`../cla-420_failure_mode_and_post_mortem_review_wide_open_3pa_frequency.md`.

**What ran.** This runner refuses `python3` and `jq -f`, so every number came from a single-line jq program pasted
inline (the programs are below). No Python was written or executed for this brief.

**Holdout.** Outcomes come from games through 2026-12-26 only. `legs_all.jsonl` ends on Dec 25, and the Dec 26 rows come
from `CLA-326_scripts/p4_fwd26_threes.jsonl`. No Dec 27 result was opened. For the quote-width check, receipts in
`data/real_bets/dec16_*`, `dec18_*`, `dec21_*` and `dec23_*` were read for `side_ask`/`side_bid` only.

Paths are relative to `research/claude_architect/reports/`. `R` = `CLA-420_scripts`.

## Files

| File | Rows | What it is |
|---|---|---|
| `pl_legs.jsonl` | 1,041 | every placed NBA threes ticket-leg in `research/loss_autopsy/legs_all.jsonl` (Dec 1–25), slim fields |
| `pl_joined.jsonl` | 1,041 | the same rows joined to the CLA-231 as-of features and box outcome (`j` = joined; 736 joined, 50 dropped on name-code collisions) |
| `univ.jsonl` | 3,420 | the two-sided universe: every Kalshi `KXNBA3PT` leg in `CLA-141_scripts/legs141.jsonl` (Dec 3–25, last pre-tip quote, result), with `placed`, `copies` and the box outcome |
| `u1_tercile_screen.jsonl` | 14 | expanding-tercile screen of 7 features × 2 sides against the mid, universe and placed subsets |
| `u2_no_wosh_wf.json` | 1 | walk-forward test of the high set-jumper-share NO-ceiling veto (85c+), with Brier |
| `t1_ticket_rescue.json` | 1 | ticket-rescue counterfactuals for the quote-width and open-share vetoes |

## Join keys

- Placed leg → feature row: `date token of ticker | first initial + surname code` (ticker player segment minus the 3-letter
  team and any digits; a trailing `SF` is tried both ways). Codes shared by two players on one date are dropped (`coll`).
  Validation: on 736 joined legs the box-score outcome agrees with the graded `result` on every row. The
  `legs_all.actual` field disagrees with the box makes on 8 of 594 rows.
- Universe → placed: `dt | code | thr | side`. 485 of 3,420 universe legs carry `placed = true`.
- Universe → outcome box: `gid | code` against `CLA-231_scripts/feat231.jsonl`. 2,778 joined.

## Programs (each one line; paste between single quotes)

```
# Extract placed threes ticket-legs
grep '3PT' research/loss_autopsy/legs_all.jsonl | jq -c 'select(.sport == "nba" and (.ticker | test("^KXNBA3PT")) and .date <= "2026-12-26") | {tag, tk: .combo, d: .date, sd: .slate_date, nl: .ticket_n_legs, nm: .ticket_n_missed, won: .ticket_won, m: .ticker, s: .side, prot: (.ticker | test("3PTPROT")), pl: .player, a: .ask, mp: .model_p, cu: .cal_use, r: .result, thr, act: .actual, min: .minutes, dnp, st: .starter, pid: .player_id, gid: .event_id, tm: .team_margin, l10: .l10_reach, l5m: .l5_min, sm: .season_min, mg: .margin, inj: .injury_at_entry, recon: .reconstructed}' > R/pl_legs.jsonl

# Join to as-of features (collision guard)
cat CLA-231_scripts/feat231.jsonl R/pl_legs.jsonl | jq -n -c 'def nc: (split(" ") | map(select(. as $w | ["Jr.", "Jr", "Sr.", "II", "III", "IV"] | index($w) | not))) as $w | (($w[0][0:1]) + ($w[-1])) | gsub("[^A-Za-z]"; "") | ascii_upcase; def tdate: (.m | split("-")[1][0:7]) as $t | ({"JAN": "01", "FEB": "02", "MAR": "03", "OCT": "10", "NOV": "11", "DEC": "12"}[$t[2:5]]) as $mo | ("20" + $t[0:2] + "-" + $mo + "-" + $t[5:7]); def tcode: (.m | split("-")[2][3:] | gsub("[0-9]"; "")); reduce inputs as $r ({F: {}, C: {}, L: []}; if ($r | has("ytpa")) then ($r.date + "|" + ($r.n | nc)) as $key | (if .F[$key] != null and .F[$key].id != $r.id then .C[$key] = true else . end) | .F[$key] = $r else .L += [$r] end) | .F as $F | .C as $C | .L[] | . as $l | (tdate) as $td | (tcode) as $tc | ([$td + "|" + $tc, $td + "|" + ($tc | rtrimstr("SF"))] | map(select($F[.] != null)) | .[0]) as $key | (if $key == null or $C[$key] then null else $F[$key] end) as $f | ($l.m | split("-")[3] | tonumber) as $k | . + {td: $td, tc: $tc, k: $k, j: ($f != null), coll: ($key != null and $C[$key] == true)} + (if $f then {fn: $f.n, fgid: $f.gid, wosh: $f.wosh, wost: $f.wost, push: $f.push, wo36: $f.wo36, t36: $f.t36, fg3: $f.fg3, pm: $f.pm, mu3: $f.mu3, das: $f.das, dat: $f.dat, hg: $f.hg, st0: $f.st, y3: $f.y3, ytpa: $f.ytpa, ys3: $f.ys3, ymin: $f.ymin} else {} end)' > R/pl_joined.jsonl

# Two-sided universe (placed flag + box outcome). Note the branch order: pl_joined rows also carry ytpa
cat CLA-231_scripts/feat231.jsonl R/pl_joined.jsonl CLA-141_scripts/legs141.jsonl | jq -n -c 'def nc: (split(" ") | map(select(. as $w | ["Jr.", "Jr", "Sr.", "II", "III", "IV"] | index($w) | not))) as $w | (($w[0][0:1]) + ($w[-1])) | gsub("[^A-Za-z]"; "") | ascii_upcase; reduce inputs as $r ({F: {}, P: {}, U: []}; if ($r | has("tk")) then ($r.td + "|" + $r.tc + "|" + ($r.k | tostring) + "|" + $r.s) as $q | .P[$q] = ((.P[$q] // {c: 0, prot: false}) | .c += 1 | .prot = (.prot or $r.prot)) elif ($r | has("ytpa")) then .F[$r.gid + "|" + ($r.n | nc)] = $r elif ($r.mk == "3") then .U += [$r] else . end) | .F as $F | .P as $P | .U[] | (.player | nc) as $c | ($P[.dt + "|" + $c + "|" + (.thr | tostring) + "|" + .side] // $P[.dt + "|" + $c + "SF|" + (.thr | tostring) + "|" + .side]) as $p | ($F[.gid + "|" + $c]) as $f | {dt, gid, player, c: $c, thr, side, ask, bid, mid: (if .bid != null then (.ask + .bid) / 2 else null end), cp, hit, st, wosh, wost, push, wo36, o36, t36, fg3, das, dat, dao, hg, pmin, placed: ($p != null), copies: ($p.c // 0), pprot: ($p.prot // false), fj: ($f != null), pm: $f.pm, mu3: $f.mu3, ytpa: $f.ytpa, y3: $f.y3, ymin: $f.ymin}' > R/univ.jsonl
```

The analysis passes (P1 placed cells, P2 ticket attribution, P3 miss decomposition, U1 tercile screen, U2 NO walk-forward,
U3 surge by tercile, U4 placed against passed, W1 width, C1 pair correlation, T1 ticket rescue, D1 Dabble walk-forward,
F26 Dec 26 forward) are each given in full in the report's appendix A, in the form they ran.

## Check values

| Check | Value |
|---|---|
| `pl_legs.jsonl` | 1,041 rows, 144 tickets, 15 dates, 688 unique leg-sides, 912 hit / 121 miss / 8 void, 231 protected rows |
| `pl_joined.jsonl` | 736 joined, 50 collision drops, 0 outcome disagreements with `result` |
| `univ.jsonl` | 3,420 legs, 17 dates, 485 placed, 2,778 with box outcome, 3,272 tight (< 5c) |
| U2 | 1,155 test legs; hi 354 at −0.6 ± 1.7 pp vs mid; diff −2.1 ± 1.6; Brier 0.07930 (mid) vs 0.07932 (shifted) |
| T1 | width veto: 22 tickets, 9 misses removed, 0 rescued; open-share NO veto: 45 tickets, 15 misses removed, 0 rescued |
