# CLA-481 scripts: failure-mode and post-mortem review, Top 120 scored threads

Written Dec 27, 2026, 11:20 to about 11:50 PM PT, by Claude Architect worker 3.

- Every number in the report came from a single-line inline `jq` program, run from the repo root with absolute paths on both sides of each redirect.
- The runner refused `python3`, so the report's Python prototype (§9) was never executed.
- No SQLite database, network call, RFQ or order was used. Every input row is dated Dec 26, 2026 or earlier.

`R` = `/workspace/master-betting/research/claude_architect/reports` and `O` = `R/CLA-481_scripts`. Write both out in full when pasting.

## Inputs (re-used, not copied)

- `R/CLA-473_scripts/pl473.jsonl`: 9,481 placed ticket-legs, Dec 3–26 (see the CLA-473 README for the build).
- `R/CLA-286_scripts/s4_trk_flags.jsonl`: tracked legs with first and last quote and `c1`.
- `R/CLA-088_scripts/legs_u.jsonl`: graded Dabble legs.
- `R/CLA-202_scripts/labels.jsonl`: thread labels. They run one rank behind the catalog from catalog row 37 onward.

## Shared definitions (pasted into each program)

```
def md: (.cpt // .mp);
def s3: ((.cls=="PROT_FLOOR_YES" and .a < 0.96) or .cls=="STD_PROP_YES" or .sport=="ncaab");
def st: (length) as $n | if $n==0 then {n:0} else ((map(.y - .mid)|add)/$n) as $g | ((group_by(.game)|map(map(.y - .mid - $g)|add)|map(.*.)|add|sqrt)/$n) as $se | {n:$n, g:(map(.game)|unique|length), miss:(map(select(.y==0))|length), hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.mid)|add/$n)*1000|round/10), ask:((map(.a)|add/$n)*1000|round/10), gap:($g*1000|round/10), se:($se*1000|round/10), z:(if $se>0 then ($g/$se*100|round/100) else null end), br:((map(pow(.y - .mid;2))|add/$n)*100000|round/100000)} end;
def nullp($n;$m;$k): if $m==0 or $k < $m or $k >= $n then 0 else (reduce range(0;$m) as $i (1; . * ($k - $i)/($n - $i))) end;
def prod: reduce .[] as $x (1; . * $x);
def pb($ps): reduce $ps[] as $p ([1]; . as $d | [range(0; ($d|length)+1)] | map(. as $k | (if $k < ($d|length) then $d[$k]*(1-$p) else 0 end) + (if $k > 0 then $d[$k-1]*$p else 0 end)));
```

- Unique-leg universe: `map(select(.mid != null and .b != null and .b >= 0.30)) | sort_by(.ts) | unique_by(.tk+"|"+.sd)`.
- Ticket universe: `group_by(.ticket) | map(select(all(.mid != null)))`, which leaves 223 tickets.

## Passes

**p1 (`p1_flag_calibration.jsonl`, report §3.1, §3.3)**

Flags on the unique-leg universe, each reported as `all`, `xs3`, `early` (d ≤ 12-15) and `late`:

- AGR_FAIL = `md != null and .mid >= 0.90 and md < 0.90`
- AGR_BOTH
- MID90_NOMODEL
- DIS5 = `|md − mid| ≥ 0.05`
- E3 = `md − mid ≥ 0.03`
- DRIFT_DN / UP / FLAT = `mid − fm` ≤ −0.03 / ≥ 0.03 / |·| < 0.03
- CLV_NEG3 / POS3 / FLAT on `mv` (cents)
- NCAAB

Check: ALL 4,545, hit 86.0, mid 86.1. AGR_FAIL 251, +4.3, z 3.46.

**p2 (`p2_ticket_cf.jsonl`, report §3.1–3.4)**

- Drop rules as flags, plus two structural rules:
  - SAMEPLAYER: group by `.unit`, keep the highest mid, drop the rest.
  - SAMEGAME2: group by `.game`, keep the top 2 by mid.
- Each rule runs on raw tickets and on tickets with S3 legs removed (empty tickets are discarded, leaving 214).
- Fields per rule: affected, emptied, dropped, drop_miss, drop_win, rescued (all kept legs hit, M > 0), null_exp (Σ nullp), le1 before/after, and mean log-multiplier lost.
- Check: S3 raw rescued 31 against 12.1. E3 after S3 13 against 12.42.

**p3 (`p3_agree_fail_decomp.json`, §3.1):** AGR_FAIL legs by class, sport and `p96`, with histograms of `md − a` and `md − mid`.

**p4 (`p4_universe_flags.jsonl`, §3.1, §3.3)**

- Rows: `s4_trk_flags`, filtered to `tight == true`, `lm`, `y`, `la` present, `0.85 ≤ la < 0.98` and `d ≤ 12-26` (13,193 legs).
- The same flags use `c1` as the model and `lm` as the price, with game key `.g`.
- Check: ALL 90.1 against 90.0.

**p5 (`p5_ticket_record_vs_expected.json`, §4.1)**

- Per ticket: win (all hit), pm = Π mid, pa = Π ask, pl = Π (lm // mid).
- Poisson-binomial `pb` gives P(≥ wins) and P(0). Rows are grouped by the 1/pa band.
- Check: 1 win; E at mid 4.663, at ask 5.773.

**p6 (`p6_short_tickets.json`, §4.1)**

- Covers tickets with 1/pa ≤ 25.
- Per ticket: n, misses, expected misses, Π mid, multiplier, S3 legs and misses, games, units, and the class/sport/ask of each miss.
- Also reports P(≤ 1 win) for all tickets (0.030) and for short tickets (0.061).

**p7 (`p7_dabble_agreement.json`, §3.6):** `legs_u` rows with `in16 == true`, `hit` present and `pm` present, `dec > 1`, and q = 1/dec. Cells at 0.70, edge cells, eras, and the hit distribution of 16-leg slips.

**p8 (`p8_close_coverage.json`, §5):** the unique-leg universe split by `lm` present or absent, by class, sport and date.

**p9 (`p9_model_vs_mid_brier.jsonl`, §3.2)**

- Brier of mid, ask, model, min and average, plus the paired Δ against the mid with a date-clustered SE.
- Trap: `def br($f)` evaluates `$f` against the array and fails. Write `def br(f)`.

**p10 (`p10_class_table.jsonl`, §3.5):** unique legs excluding NCAAB, grouped by class, with `*PROT` split at 96c.

**p11 (`p11_pair_dependence.json`, §3.4)**

```
jq -s -c 'map(select(.mid != null and .b != null and .b >= 0.30 and .mid < 0.99)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) | group_by(.game) | map(. as $G | [range(0; $G|length) as $i | range($i+1; $G|length) as $j | $G[$i] as $x | $G[$j] as $z | {sp:(if $x.unit == $z.unit then "same_player" else "same_game" end), sport:$x.sport, bm:((1 - $x.y)*(1 - $z.y)), eb:((1 - $x.mid)*(1 - $z.mid)), cls2:([$x.cls, $z.cls]|sort|join("+"))}]) | flatten | group_by(.sp) | map({sp:.[0].sp, pairs:length, both_miss:(map(.bm)|add), exp:(map(.eb)|add*10|round/10), ratio:(((map(.bm)|add)/(map(.eb)|add))*100|round/100), by_sport:(group_by(.sport)|map([.[0].sport, length, (map(.bm)|add), (map(.eb)|add*10|round/10)]))})' R/CLA-473_scripts/pl473.jsonl > O/p11_pair_dependence.json
```

Check: same_player 5,026 pairs, 203 against 95.1.

**p12 (`p12_fix_set_replay.jsonl`, §4.2)**

```
jq -s -c 'def prod: reduce .[] as $x (1; . * $x); def s3: (...); def dedupe: group_by(.unit) | map(sort_by(0 - .mid) | .[0]); def nflcap: (map(select(.sport != "nfl"))) + (map(select(.sport == "nfl")) | group_by(.game) | map(sort_by(0 - .mid) | .[0:2][])); def keep($r): if $r=="RAW" then . elif $r=="S3" then map(select(s3|not)) elif $r=="S3_DEDUP" then (map(select(s3|not)) | dedupe) elif $r=="S3_DEDUP_NFL2" then (map(select(s3|not)) | dedupe | nflcap) elif $r=="DEDUP" then dedupe else . end; group_by(.ticket) | map(select(all(.mid != null))) as $T | ["RAW","DEDUP","S3","S3_DEDUP","S3_DEDUP_NFL2"] | map(. as $r | ($T|map(. as $L | ($L|keep($r)) as $K | {n:($L|length), k:($K|length), win:(($K|length)>0 and ($K|all(.y==1))), m:($K|map(1 - .y)|add // 0), em:($K|map(1 - .mid)|add // 0), pm:(if ($K|length)>0 then ($K|map(.mid)|prod) else 0 end), x:(if ($K|length)>0 then ($K|map(1/.a)|prod) else 0 end), stake:$L[0].stake})) as $X | {rule:$r, tickets, legs, misses, exp_miss_mid, wins, exp_wins_mid, le1, med_x, gross_replay:(win stake*x*0.881), exp_gross_mid:(stake*x*pm*0.881), stake}) | .[]' R/CLA-473_scripts/pl473.jsonl > O/p12_fix_set_replay.jsonl
```

- The output object fields are sums or medians over `$X`; the run wrote each one out in full.
- Check: S3_DEDUP_NFL2 37 wins, $333.91.

**p13 (`p13_fix_set_folds.jsonl`):** the same as p12, split at d ≤ 12-15 and d > 12-15. It outputs `[fold, rule, tickets, wins, E wins, misses, E misses]`.

## Traps met

- `def f($x)` with a filter argument evaluates against the caller's input. Use `def f(x)` for per-row filters.
- `fm` (first tracked mid) has no timestamp, so "drift before placement" may include some rows after placement.
- The `*PROT` YES and NFL placed legs have no tracked close at all (`lm` null on 728 of 728 and 269 of 269).
