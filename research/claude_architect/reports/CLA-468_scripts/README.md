# CLA-468 scripts: post-mortem of the "Top gaps we are NOT doing yet" list

Support files for `../cla-468_failure_mode_and_post_mortem_review_top_gaps_we_are_not_doin.md`.

- **When and how:** 2026-12-27, 11:01–11:30 PM PT, as single-line inline `jq` programs. Python and DuckDB are not available in this runner, so `cla468_gap_shadow.py` is **unexecuted**.
- **What was not touched:** no database, network call, RFQ, order or production file.
- **Data window:** graded data stop at Dec 26 (NBA features at Dec 25, NHL goalie table at Dec 22).
- **Path abbreviation:** `R` = `/workspace/master-betting/research/claude_architect/reports`.

## Files

| File | Rows | Content |
|---|---|---|
| `legs468_nba.jsonl` | 5,954 | Placed NBA PTS, REB, AST and 3PT ticket-legs (Protected and standard). `match` = same, flip or none. When matched, the CLA-189 features: `mid w pp pf sd mean n l5 l10 l20 qp qf qanc r fhit`. |
| `nhl468.jsonl` | 2,018 | Placed NHL ticket-legs. `teams` (NHL codes), `pi` (player's team index), `g0`/`g1`/`own`/`opp` = {p (walk-forward P(No.1 starts)), isn1, gga, stn, chk}. |
| `ladder468.jsonl` | 107 | Placed NBA tail rungs joined to `CLA-189_scripts/ladder_inv.jsonl` (`pmed`, `pmean`). |
| `p1_nba_gap_cells.json` | — | Placed cells by flag × fold × leg type. |
| `p2_universe_gap_cells.json` | — | Offered-universe cells (80–98c) against the mid and the ask. |
| `p3_ticket_rescue.json`, `p3b_ticket_rescue_counts.json` | — | Ticket rescues against the exact random-drop control, all 277 tickets. |
| `p4_walkforward_brier.json` | — | Logit-shift fits on fold A and fold B, with cross-fold Brier. |
| `p5_nhl_goalie_cells.json` | — | NHL cells by goalie-start prior and oracle. |
| `p6_dabble_light.json` | — | Dabble lights by band, period and slip. |
| `p7_live_residual.json` | — | Unique legs that survive today's rules (Protected at 96c+ or NO). |
| `p8_incremental_after_current_rules.json` | — | Ticket rescues for each gap flag after removing PROT_LT96, standard YES and NCAAB. |
| `cla468_gap_shadow.py` | — | Shadow-flag prototype (unexecuted). |

## Check values

- **NBA join:** same 3,566, flip 20, none 2,368. Outcome mismatches with the tracker `hit`: 0. Unique matched legs with an ask: 1,957 on 12 slates.
- **NHL join:** 2,018 legs, all team codes parsed; 1,916 with both goalie rows; 1,819 with an opponent row; `chk` false on 0 rows.
- **p1, all matched:** n 3,314, ask 88.2, hit 85.5. **HL_UP:** n 245, gap −14.6 ± 3.4.
- **p2, universe all:** n 8,667, mid 87.3, hit 87.1.
- **p3b:** PROT_LT96 rescues 26 against 8.85 random; HL_UP 3 against 0.49.
- **p8:** 261 tickets after today's rules; 5,553 priced legs; 677 misses against 663 expected.
- **p4:** `hd` b on A −1.217, on B −1.947; Brier B 0.12065 → 0.11948.

## Key mappings

- **NBA, Kalshi → ESPN:** GSW→GS, NOP→NO, NYK→NY, SAS→SA, UTA→UTAH, WAS→WSH.
- **NBA player match:** the Kalshi token minus the 3-letter team and the jersey digits gives the initial plus surname. The ESPN slug must start with the initial and end with the surname.
- **NHL, Kalshi → NHL API:** LA→LAK, SJ→SJS, TB→TBL, NJ→NJD. Split the game code as 3+rest if both parts are valid codes, else 2+rest.
- **Goalie prior:** `CLA-110_scripts/tg.jsonl` rows with `n1id` and `n1share` present (6,352) are zipped by order with `CLA-189_scripts/goalie_wf.jsonl`.

## Pass 1 — NBA join

```
cat R/CLA-189_scripts/legs_feat.jsonl R/CLA-457_scripts/legs457.jsonl | jq -c -n 'def cm: if . == null then null else 1 - . end; {"GSW":"GS","NOP":"NO","NYK":"NY","SAS":"SA","UTA":"UTAH","WAS":"WSH"} as $TM | {"PTS":"p","REB":"r","AST":"a","3PT":"t"} as $SM | {"JAN":"01","FEB":"02","MAR":"03","OCT":"10","NOV":"11","DEC":"12"} as $MO | reduce inputs as $r ({F:{}, L:[]}; if ($r|has("ticket")) then (if $r.sport=="nba" and ($r.ser|test("^KXNBA(PTS|REB|AST|3PT)(PROT)?")) then .L += [$r] else . end) else .F[$r.d + "|" + $r.tm + "|" + $r.m + "|" + ($r.thr|tostring)] += [$r] end) | .F as $F | .L[] | (.tk|split("-")) as $p | ($p[1][0:7]) as $gc | ("20" + $gc[0:2] + "-" + $MO[$gc[2:5]] + "-" + $gc[5:7]) as $gd | ($p[2][0:3]) as $t3 | ($TM[$t3] // $t3) as $tm | ($p[2][3:]|gsub("[0-9]";"")) as $nm | ($nm[0:1]|ascii_downcase) as $ini | ($nm[1:]|ascii_downcase) as $sur | (.ser|sub("^KXNBA";"")|sub("PROT";"")) as $st | $SM[$st] as $m | ($p[3]|tonumber) as $thr | (.sd // "yes") as $side | (($F[$gd + "|" + $tm + "|" + $m + "|" + ($thr|tostring)] // []) | map(select((.k|split("|")[1]) as $k | ($k|startswith($ini)) and ($k|endswith($sur))))) as $c | (($c|map(select(.side==$side))|first) // null) as $same | (($c|map(select(.side!=$side))|first) // null) as $oth | ($same // $oth) as $f | {ticket, tk, d, gd:$gd, a, y, cls, ser, stat:$st, side:$side, prot:(.ser|test("PROT")), tag, st, match:(if $same then "same" elif $oth then "flip" else "none" end)} + (if $f == null then {} else ($f | {g, k, n, mean, sd, pf, pp, thr, r, qanc}) + (if $same then ($f|{mid, w, l5, l10, l20, qp, qf, fhit:.hit}) else ($f|{mid:(.mid|cm), w, l5:(.l5|cm), l10:(.l10|cm), l20:(.l20|cm), qp:(.qp|cm), qf:(.qf|cm), qanc:(.qanc|cm), fhit:(.hit|cm)}) end) end)' > R/CLA-468_scripts/legs468_nba.jsonl
```

## Flag definitions (used in passes 1–8)

```
s  = +1 (yes) / -1 (no)
hd = s*(pp - pf)/sd          HL_UP: hd >= 0.151   HL_DROP: hd <= -0.108
qg = qp - a                  QP_UNDER: qg <= -0.094   QP_OVER: qg >= 0.041
an = qanc - qp (PTS only)    ANCH_AG: an <= -0.055    ANCH_FOR: an >= 0.065
L10_RED: l10 <= 0.81   L10_YEL: 0.81 < l10 < 0.95   L10_GRN: l10 >= 0.95
GOALIE_LO (NHL PROP_CEILING_NO): opp.p < 0.42
live (today's rules): (prot and a >= 0.96) or side == "no"
```

## Shared jq helpers

Date-clustered cell (`y` outcome, `a` baseline):

```
def cell($r): if ($r|length)==0 then {n:0} else ($r|length) as $n | ($r|map(.y - .a)|add/$n) as $m | ($r|group_by(.d)) as $g | ($g|length) as $D | {n:$n, D:$D, ask:(($r|map(.a)|add)/$n*1000|round/10), hit:(($r|map(.y)|add)/$n*1000|round/10), gap:($m*1000|round/10), se:(if $D>1 then ((($D/($D-1))*($g|map((map(.y - .a - $m)|add)|.*.)|add)|sqrt)/$n*1000|round/10) else null end)} end;
```

Exact random-drop rescue probability. A ticket has n legs and m misses, and k legs are dropped. The probability that all m misses are among the k dropped legs is C(n−m, k−m)/C(n, k):

```
def lC($n;$k): ((($n+1)|lgamma) - (($k+1)|lgamma) - (($n-$k+1)|lgamma));
rnd = if m > 0 and k >= m then exp(lC(n-m; k-m) - lC(n; k)) else 0
```

Logit-shift walk-forward (Newton, 25 steps): `p = sigmoid(logit(a) + b*x)`. Fit `b` on one fold and score Brier on the other.

## Passes 2–8

The exact one-line programs are as run in the session transcript. Their structure:

- **Pass 2:** `legs_feat.jsonl` filtered to ask 0.80–0.98 with a mid. Flags as above, using `ask` in place of `a`. Cells against `mid` and `ask`; fold split at Dec 14.
- **Pass 3/3b:** `cat legs468_nba.jsonl tk457.jsonl | jq -s`. Build tk → flags, merge with the `tk457` leg `f` flags, then for each rule set count dropped legs, dropped misses, passed winners, rescues and random expectation.
  - Pass 3 printed null leg counts because of the `{k}` shorthand; pass 3b fixes it.
  - Pass 3b's "expected misses" column treats unpriced legs as misses. Use pass 8's priced-only version instead.
- **Pass 4:** unique matched legs with 0.5 < a < 0.995 and `hd` non-null. Features `hd`, `up`, `upy`, `l10r`.
- **Pass 5:** `nhl468.jsonl` cells, as listed in the report's gap 2 table.
- **Pass 6:** `dabble_tl.jsonl` bands. Red ≤ 0.4, green ≥ 0.8; `pm` is the implied probability.
- **Pass 7:** unique legs, `live` subset cells, and HL_UP by stat.
- **Pass 8:** `cat legs468_nba.jsonl nhl468.jsonl tk457.jsonl | jq -s`. Drop `cur` legs (PROT_LT96 flag, STD_PROP_YES, NCAAB), then add each gap rule. Expected misses use priced legs only.
  - **Trap:** Protected copies with `a = null` carry no PROT_LT96 flag and survive this filter. Take the ask from any priced copy before the 96c cut.

## NHL join (pass for `nhl468.jsonl`)

```
cat R/CLA-110_scripts/tg.jsonl R/CLA-189_scripts/goalie_wf.jsonl R/CLA-457_scripts/legs457.jsonl | jq -c -n '{"LA":"LAK","SJ":"SJS","TB":"TBL","NJ":"NJD"} as $KM | ["ANA","BOS","BUF","CAR","CBJ","CGY","CHI","COL","DAL","DET","EDM","FLA","LA","MIN","MTL","NJ","NSH","NYI","NYR","OTT","PHI","PIT","SEA","SJ","STL","TB","TOR","UTA","VAN","VGK","WPG","WSH"] as $KC | {"DEC":"12","NOV":"11"} as $MO | reduce inputs as $r ({T:[], G:[], L:[]}; if ($r|has("gid")) then (if $r.n1id != null and $r.n1share != null then .T += [$r] else . end) elif ($r|has("ck")) then .G += [$r] elif ($r|has("ticket")) then (if $r.sport=="nhl" then .L += [$r] else . end) else . end) | (.G) as $G | (.T | to_entries | map(.value + {p:$G[.key].p, chk:($G[.key].d == .value.d and $G[.key].gga == .value.gga)}) | map(select(.d >= "2026-11-01")) | map({key:(.d + "|" + .t), value:{p, isn1, chk, stn, gga}}) | from_entries) as $X | .L[] | (.tk|split("-")) as $q | ($q[1][0:7]) as $gc | ("20" + $gc[0:2] + "-" + $MO[$gc[2:5]] + "-" + $gc[5:7]) as $gd | ($q[1][7:]) as $tt | (if ($KC|index($tt[0:3])) != null and ($KC|index($tt[3:])) != null then [$tt[0:3], $tt[3:]] elif ($KC|index($tt[0:2])) != null and ($KC|index($tt[2:])) != null then [$tt[0:2], $tt[2:]] else null end) as $tm | (if $tm == null or ($q|length) < 3 then null else ($q[2]) as $tok | (if ($tok|startswith($tm[0])) and ((($tok|startswith($tm[1])) and ($tm[1]|length) > ($tm[0]|length))|not) then 0 elif ($tok|startswith($tm[1])) then 1 else null end) end) as $side_i | ($tm // [null,null] | map(if . == null then null else ($KM[.] // .) end)) as $nt | ($X[$gd + "|" + ($nt[0] // "")]) as $g0 | ($X[$gd + "|" + ($nt[1] // "")]) as $g1 | {ticket, tk, d, gd:$gd, a, y, cls, ser, sd, teams:$nt, pi:$side_i, g0:$g0, g1:$g1, own:(if $side_i == 0 then $g0 elif $side_i == 1 then $g1 else null end), opp:(if $side_i == 0 then $g1 elif $side_i == 1 then $g0 else null end)}' > R/CLA-468_scripts/nhl468.jsonl
```
