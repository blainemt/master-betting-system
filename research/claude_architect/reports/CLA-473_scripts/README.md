# CLA-473 scripts: failure-mode and post-mortem review, niche models and reverse-engineered sharp accounts

Written Dec 27, 2026, 11:08–11:45 PM PT, by Claude Architect worker 7.

- Every number in the report came from a single-line inline `jq` program, run from the repo root with absolute paths on both sides of each redirect.
- The runner refused `python3`, so `cla473_niche_sharp_postmortem.py` was **not executed**. Its first run should be `python3 cla473_niche_sharp_postmortem.py --selftest`, which must print `selftest ok`.
- No SQLite database, network call, RFQ or order was used.
- Every input row is dated Dec 26, 2026 or earlier.

`R` = `/workspace/master-betting/research/claude_architect/reports` and `O` = `R/CLA-473_scripts`. Write both out in full when pasting, because the runner refuses shell variables.

## Inputs (re-used, not copied)

- `R/CLA-453_scripts/legs453.jsonl`: 10,953 placed ticket-legs, Dec 3–26, with placement ask, bid, mid, `p_engine`, `cp`, `mp` and result.
- `R/CLA-286_scripts/s4_trk_flags.jsonl`: 26,977 tracked legs with first and last quote and `c1` (cal_p at the last quote).
- `R/CLA-456_scripts/tk.jsonl` and `settle.jsonl`: ticket fill price and settlement revenue.
- `R/CLA-088_scripts/legs_u.jsonl`: Dabble graded slip legs.

## Build: `pl473.jsonl` (9,481 rows)

```
cat R/CLA-286_scripts/s4_trk_flags.jsonl R/CLA-453_scripts/legs453.jsonl | jq -c -n 'reduce inputs as $r ({T:{}, A:[]}; if ($r|has("ticket")) then .A += [$r] else .T[$r.tk+"|"+$r.sd] = {fm:$r.fm, lm:$r.lm, la:$r.la, fa:$r.fa, c1:$r.c1} end) | .T as $T | .A[] | select(.a != null and .d <= "2026-12-26") | ($T[.tk+"|"+.sd] // {}) as $t | (if (.cp != null and .cp != .a) then .cp else null end) as $cpt | {tk, sd, sport, cls, se, game, unit, ticket, tag, ts, d, y, stake, a, b, w, mid, qc, pe:.p_engine, cp, cpt:$cpt, mp, p96:.prot_below_96, fm:$t.fm, lm:$t.lm, la:$t.la, kap:(if (.mid != null and .mid > 0 and .mid < 1 and .a < 1) then ((.a|log)/(.mid|log)) else null end), mv:(if ($t.lm != null and .mid != null) then ((($t.lm - .mid)*100)|round) else null end)}' > O/pl473.jsonl
```

Check values:

| Field | Count |
|---|---:|
| Rows | 9,481 |
| `lm` present | 4,478 |
| `cpt` present | 4,597 |
| `mp` present | 5,291 |
| Tickets | 232 |
| Unique legs | 4,751 |
| `mid` present | 9,156 |

## Shared helper

`st` gives n, games, hit, mid, ask, hit − mid, game-clustered SE, z and Brier:

```
def st: (length) as $n | if $n==0 then {n:0} else ((map(.y - .mid)|add)/$n) as $g | ((group_by(.game)|map(map(.y - .mid - $g)|add)|map(.*.)|add|sqrt)/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mid:((map(.mid)|add/$n)*1000|round/10), ask:((map(.a)|add/$n)*1000|round/10), gap:($g*1000|round/10), se:($se*1000|round/10), z:(if $se>0 then ($g/$se*100|round/100) else null end), br:((map(pow(.y - .mid;2))|add/$n)*100000|round/100000)} end;
```

Flags:

```
def fl($f): if $f=="E3_pe" then (.pe - .mid >= 0.03) elif $f=="E3_cpt" then (.cpt != null and .cpt - .mid >= 0.03) elif $f=="E3_mp" then (.mp != null and .mp - .mid >= 0.03) elif $f=="D2_pe" then (.pe <= .a - 0.02) elif $f=="D2_cpt" then (.cpt != null and .cpt <= .a - 0.02) elif $f=="B98" then (.a >= 0.98) elif $f=="B85" then (.a < 0.85) elif $f=="K95" then (.kap != null and .kap >= 0.95) elif $f=="K85" then (.kap != null and .kap < 0.85) elif $f=="RISE12" then (.mv != null and .mv >= 1 and .mv <= 2) elif $f=="FALL3" then (.mv != null and .mv <= -3) elif $f=="ALL" then true else false end;
```

## Passes

**p1 (flag calibration, report §3.1):**

```
jq -s -c '<st><fl> map(select(.mid != null and .b != null and .b >= 0.30)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) as $U | ["ALL","E3_pe","E3_cpt","E3_mp","D2_pe","D2_cpt","B98","B85","K95","K85","RISE12","FALL3"] | map(. as $f | {f:$f, all:($U|map(select(fl($f)))|st), early:($U|map(select(.d <= "2026-12-15" and fl($f)))|st), late:($U|map(select(.d > "2026-12-15" and fl($f)))|st), xncaab:($U|map(select(.sport != "ncaab" and fl($f)))|st)}) | .[]' O/pl473.jsonl > O/p1_flag_calibration.jsonl
```

- Check: ALL 4,545 legs, hit 86.0, mid 86.1; D2_pe 640, −3.9 pp, z −1.85.
- Trap: the first run had no `b >= 0.30` filter. Empty books then gave E3_pe a spurious +43 pp early gap.
- The D2_pe decomposition (report §3.2) is the same rows restricted to `d > 2026-12-15`, grouped by `[.cls, f]`, `[.sport, f]` and `.d`. On flagged rows, `pe − a` has minimum, median and maximum all equal to −0.06.

**p2 (ticket counterfactuals with exact random-drop null, §4.1):**

```
jq -s -c 'def prod: reduce .[] as $x (1; . * $x); def nullp($n;$m;$k): if $m==0 or $k < $m or $k >= $n then 0 else (reduce range(0;$m) as $i (1; . * ($k - $i)/($n - $i))) end; def drop($r): if $r=="E3_model" then ((.cpt != null and .cpt - .mid >= 0.03) or (.mp != null and .mp - .mid >= 0.03)) elif $r=="D2_cpt" then (.cpt != null and .cpt <= .a - 0.02) elif $r=="K85" then (.kap != null and .kap < 0.85) elif $r=="B85" then (.a < 0.85) elif $r=="B98" then (.a >= 0.98) elif $r=="WIDE5" then (.w != null and .w >= 5) elif $r=="P96" then (.cls=="PROT_FLOOR_YES" and .a < 0.96) elif $r=="STDYES" then (.cls=="STD_PROP_YES") elif $r=="NCAAB" then (.sport=="ncaab") elif $r=="FALL3_pm" then (.mv != null and .mv <= -3) elif $r=="RISE12_pm" then (.mv != null and .mv >= 1 and .mv <= 2) elif $r=="STAND3" then ((.cls=="PROT_FLOOR_YES" and .a < 0.96) or .cls=="STD_PROP_YES" or .sport=="ncaab") elif $r=="STAND3_E3" then (... or E3) elif $r=="STAND3_K85" then (... or K85) else false end; group_by(.ticket) | map(select(all(.mid != null))) as $T | [rules] | map(. as $r | ($T|map(. as $L | ($L|map(select(drop($r)))) as $D | ($L|map(select(drop($r)|not))) as $K | ($L|length) as $n | ($L|map(1 - .y)|add) as $M | {nd:($D|length), dm:($D|map(1 - .y)|add // 0), dh:($D|map(.y)|add // 0), dE:($D|map(1 - .mid)|add // 0), resc:(($D|length)>0 and ($K|length)>0 and ($K|all(.y==1)) and ($D|any(.y==0))), xr:(if ($K|length)>0 and ($D|length)>0 then (($K|map(.mid)|prod) - ($L|map(.mid)|prod)) else 0 end), nul:(if ($K|length)>0 then nullp($n;$M;($D|length)) else 0 end), le1a:(($K|length)>0 and (($K|map(1 - .y)|add)<=1)), le1b:($M<=1), mk:(if ($K|length)>0 then ($K|map(1/.a)|prod) else null end), ma:($L|map(1/.a)|prod), emp:(($K|length)==0)})) as $X | {rule:$r, tickets, affected, emptied, legs_dropped, dropped_misses, passed_winners, exp_miss_mid, rescued, rescued_exp_mid, random_null, le1_before, le1_after, med_mult_all, med_mult_keep}) | .[]' O/pl473.jsonl > O/p2_ticket_counterfactuals.jsonl
```

- The `...` stands for the STAND3 expression, written out in full in the run.
- The output object sums or medians each `$X` field.
- Check: 223 tickets; P96 rescued 23 against a null of 5.82; E3 24 against 20.21.

**p3 (κ vs mid rebuild, §4.5):**

```
jq -s -c 'def prod: reduce .[] as $x (1; . * $x); def comp: (.mid != null and .b != null and .b >= 0.30 and .a < 0.98 and (.cls=="PROT_FLOOR_YES" and .a < 0.96 | not) and .cls != "STD_PROP_YES" and .sport != "ncaab" and .kap != null); def build($L; $M; key): ($L|map(select(comp))|sort_by(key)|unique_by(.unit)|sort_by(key)) as $C | (reduce $C[] as $x ({s:[], m:1}; if .m >= $M then . else {s:(.s + [$x]), m:(.m / $x.a)} end)) as $R | if $R.m >= $M then {ok:true, n:($R.s|length), c:($R.s|all(.y==1)), pm:($R.s|map(.mid)|prod), pa:($R.s|map(.a)|prod), mult:$R.m, miss:($R.s|map(1 - .y)|add)} else {ok:false} end; group_by(.ticket) as $T | [10,25,50,100,250] | map(. as $M | ($T|map(. as $L | {k:build($L;$M;(0 - .kap, 0 - .mid)), m:build($L;$M;(0 - .mid))})) as $X | ($X|map(select(.k.ok and .m.ok))) as $B | {M:$M, both:($B|length), kap:{...}, mid:{...}}) | .[]' O/pl473.jsonl > O/p3_kappa_rebuild.jsonl
```

Assumption: `unique_by(.unit)` keeps the best-ranked leg per player only because jq's `group_by` sort is stable and the input is already sorted by the ranking key. The re-sort afterwards restores rank order. If a jq build used an unstable sort, the kept leg per player would be arbitrary. That would affect both arms equally.

**p4 (stake conviction and edge share, §4.6, §4.4):** builds per-ticket `{stake, n, win, pm: Π mid, pa: Π ask, M, ne3}`, sorts by stake and cuts quintiles with `$S[(q*n/5|floor):((q+1)*n/5|floor)]`. It reports top-5% stake share, and groups by `ne3/n` at 0.1 and 0.3. The decomposition adds `e3M`, `e3E`, `xM`, `xE` and the `*PROT` <96c share. P(0 wins) is `map(1 - .pm)|prod` over the ≥30% group, which gives 0.015.

**p5 (Dabble, §4.9):** on `R/CLA-088_scripts/legs_u.jsonl` with `in16 == true`, `dec > 1` and `hit != null`. `e = pm − 1/dec` for model rows and `book − 1/dec` for book rows. Splits are ≥ 0.03, 0–0.03 and < 0, plus by era and by implied band. Trap: `map(.pm // .book)|add` treats nulls as 0, so the `pm` column of the `all` and `by_imp` rows is wrong. The report does not use it.

**p6 (E3 decomposition):** on two-sided rows. It reports placement-level E3 against the rest, unique E3 by class, sport and edge size (3–5, 5–10, 10c+), and reuse buckets (1, 2–4, 5+ placements per leg).

**p7 (floor on proxy, §4.7):** unique two-sided legs: `a >= 0.85 and mid < 0.85`; `mid >= 0.85`; `a < 0.85` by class; the same with S3 removed; and `mid >= 0.90, a < 0.98`, S3 removed.

**p8 (incremental after S3, §4.2):** the p2 program with each ticket first filtered to legs not in S3 (empty tickets removed). Its rules are B85, MID85, E3, E5, D2, K85 and WIDE5, and it adds `rescued_mults`.

**p9 (sole-miss killers, §4.3):**

```
jq -s -c 'def e3: (...); def s3: (...); map(select(.mid != null)) | group_by(.ticket) | map(select(map(1 - .y)|add == 1)) as $one | {one_miss_tickets:($one|length), sole_killers:($one|map(map(select(.y==0))|.[0])|group_by(.tk+"|"+.sd)|map({tk:.[0].tk, cls:.[0].cls, a:.[0].a, mid:.[0].mid, e3:(.[0]|e3), s3:(.[0]|s3), kills:length})|sort_by(0 - .kills)), ...}' O/pl473.jsonl > O/p9_sole_miss_killers.json
```

Check: 13 one-miss tickets; S3 9 of 13; E3 but not S3, 2 of 13.

**p10 (walk-forward offsets, §3.4):**

```
jq -s -c 'def fl($f): (...); map(select(.mid != null and .b != null and .b >= 0.30)) | sort_by(.ts) | unique_by(.tk+"|"+.sd) as $U | ($U|map(.d)|unique) as $D | ["E3","D2","K85","WIDE5"] | map(. as $f | ($U|map(select(fl($f)))) as $F | [$D[] as $d | ($F|map(select(.d < $d))) as $tr | ($F|map(select(.d == $d))) as $te | select(($tr|length) >= 100 and ($te|length) > 0) | (($tr|map(.y - .mid)|add)/(($tr|length) + 200)) as $sh | $te[] | ([([.mid + $sh, 0.995]|min), 0.01]|max) as $p | {d:$d, y, mid, p:$p, dB:(pow(.y - $p;2) - pow(.y - .mid;2)), sh:$sh}] as $R | ... paired Brier, date-clustered ...) | .[]' O/pl473.jsonl > O/p10_walkforward_offsets.jsonl
```

Check: E3 646 test legs, ΔBrier +0.00054, z 1.61.

**p11 (universe passed winners, §3.3):**

```
cat O/pl473.jsonl R/CLA-286_scripts/s4_trk_flags.jsonl | jq -c -n 'reduce inputs as $r ({P:{}, O:[]}; if ($r|has("ticket")) then .P[$r.tk+"|"+$r.sd] = 1 else (if ($r.tight == true and $r.lm != null and $r.y != null and $r.la != null and $r.la >= 0.85 and $r.la < 0.98 and $r.d <= "2026-12-26") then .O += [$r] else . end) end) | .P as $P | .O | map(. + {pl:($P[.tk+"|"+.sd] != null), e3:(.c1 != null and .c1 - .lm >= 0.03), d2:(.c1 != null and .c1 <= .la - 0.02), ne:(.sp != "ncaab")}) | ...' > O/p11_universe_passed_winners.json
```

The tracker `st` here uses `.lm` as the price and `.g` as the game key. Check: 13,193 legs, hit 90.1, mid 90.0.

**p12 (dollars, §4.10):** per ticket, keep legs not dropped by the rule. A replay win is a non-empty kept set where every kept leg hit. Gross is stake × Π(1/ask kept), both raw and × 0.881. Expected gross is stake × Π(1/ask) × Π(mid) × 0.881 over non-empty tickets.

**Credit share (§4.8):**

```
cat R/CLA-456_scripts/settle.jsonl R/CLA-456_scripts/tk.jsonl O/pl473.jsonl | jq -c -n '... reduce inputs ... dispatch on has("mk") / has("nm") ... median of pa/price and pm/price over the 32 priced tickets'
```

Check: 223 tickets; 32 priced; 1 win with revenue $6.66; $415.85 staked; median Π ask ÷ price 0.881.

## Traps met

- `p_engine` on sub-96c `*PROT` legs equals ask − 0.06, so a "model disagrees" flag built on `p_engine` is the standing haircut.
- `cal_p` equals the ask on 39% of legs, so use `cpt` (`cal_p` only when it differs from the ask).
- Empty books (bid < 30c) produce meaningless mids and large spurious "edges". Filter on `b >= 0.30` before any calibration.
- A jq `add` over an all-null list is null and over mixed lists ignores the nulls. Guard with `// 0` and filter before averaging.
