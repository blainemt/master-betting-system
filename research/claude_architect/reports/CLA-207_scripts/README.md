# CLA-207 scripts

Report: `../cla-207_walk_forward_validation_follow_through_on_report_cla_176_wal.md`

Everything was run on 2026-12-27 as single-line inline `jq` from the repo root (the runner refuses `python3`, `duckdb` and `jq -f`). No database, no network. This brief wrote no new extract: every program reads files left by earlier briefs. `R` = `research/claude_architect/reports` and must be typed in full.

## Files

- `cla207_followthrough.py` — prototype of report section 8 (`leg_record`, `ticket_record`, `day_anchor`, `selftest`). **Never executed.** Run `python3 -I cla207_followthrough.py selftest` first. Its golden values were checked with `jq`: 0.4647, 0.9448, 0.0399.

## Shared definitions

```
def r4: (.*10000|round/10000);
def kb: if . < 0.6 then "k1_lt060" elif . < 0.8 then "k2_060_080" elif . < 0.9 then "k3_080_090" elif . < 0.95 then "k4_090_095" else "k5_095p" end;
def lab: if . < 0.6 then "L1_INEFF" elif . < 0.85 then "L2_REVIEW" else "L3_OK" end;
def cl(f): length as $n | (map(f)|add/$n) as $r | (group_by(.d) | map(map(f - $r)|add)) as $c | ($c|length) as $D | [($r*1000|round/10), (if $D>1 then (((($D/($D-1)) * ($c|map(.*.)|add))|sqrt)/$n*1000|round/10) else null end)];
def kap: ((map(.h)|add)/(map(.n)|add)) as $p | if $p >= 1 then null else (((map(.sa)|add)/(map(.n)|add)) / (0 - ($p|log))) end;
def jk: (group_by(.d)|map({n: length, h: (map(.y)|add), sa: (map(0 - (.a|log))|add), sm: (map(0 - (.m|log))|add), gm: (map(.y - .m)|add)})) as $C | ($C|length) as $D | ($C|kap) as $k | ([range(0; $D) as $j | ($C[0:$j] + $C[($j+1):])|kap]) as $J | ($C|map(.n)|add) as $N | {n: $N, D: $D, hit: ((($C|map(.h)|add)/$N)|r4), kpred: ((($C|map(.sa)|add)/($C|map(.sm)|add))|r4), kreal: (if $k == null then null else ($k|r4) end), se: (if $k == null or ($J|any(. == null)) or $D < 2 then null else (($J|add)/$D) as $mj | ((((($D - 1)/$D) * ($J|map((. - $mj)*(. - $mj))|add))|sqrt)|r4) end)};
```

`cl` returns `[mean, date-clustered SE]` in percentage points. `jk` needs rows with `d`, `y`, `a` (ask), `m` (mid) and returns realized κ with a leave-one-date-out jackknife SE. Guard `hit >= 1`: κ is undefined with no miss.

Row filter for a 90¢+ leg everywhere: `a >= 0.90 and a < 0.995`, bid above 0, mid in (0.5, 0.999). `kappa_mid = ln(a) / ln(m)`.

## Programs and golden values

1. **Dec 26 holdout (report 2.1).** `R/CLA-174_scripts/panel_dec26.jsonl`, `select(.lt < .tip)`, `m = (a + b) / 2`, group by `kh|kb`. Golden: n 418; predicted κ 0.3677 / 0.747 / 0.8594 / 0.9311; realized 0.5967 / 0.8818 / 1.0742 / 1.2891; legs at 0.98+: 25, hit 0.96.
2. **Jackknife on the CLA-176 panel (2.2).** `R/CLA-103_scripts/panel_trk.jsonl`, group by `kh|kb`, by half (`d < "2026-12-15"`), and with `sp != "ncaab"`. Golden: realized 0.4742 (0.1041) / 0.8087 (0.0605) / 0.862 (0.0655) / 0.931 (0.0567).
3. **Labels by width and class (2.2).** `R/CLA-182_scripts/panel.jsonl` (`m = .mid`, tight = `w <= 0.0505`), group by sport group, tight or wide, and `kh|lab`. Golden: NBA and NHL tight 228 / 1,238 / 3,291 legs, realized 0.3893 (0.1065) / 0.7726 (0.1533) / 0.958 (0.054); wide labelled 146 legs, hit 0.7466; tight 0.98+ NBA and NHL 321 legs, hit 0.9564.
4. **Decision time (2.3).** `R/CLA-187_scripts/asof.jsonl`, group by `hk` then `kh|lab`. Persistence: `group_by(.l)`, pair the `hk == 3` row with the `hk == 0` row, keep pairs at 0.90+ on both. Golden: 9,871 legs at 6 h, 9,063 still 0.90+; transitions L1 1,670 / 1,241 / 363, L2 145 / 1,684 / 1,396, L3 35 / 463 / 2,066.
5. **Placed legs at placement (2.4).** `R/CLA-182_scripts/placed_status.jsonl`, `select(.tmid != null and .hz_m > 0)`, `a = .ask`, `m = .tmid`, `kh` on `min(m, a)`. Golden: n 955, 12 dates; labels 21 / 248 / 686; realized 0.3565 / 0.7683 / 0.9741; hit minus mid +0.3 (0.8).
6. **Build order (2.5).** Both `R/CLA-182_scripts/panel.jsonl` and `R/CLA-174_scripts/panel_dec26.jsonl` as file arguments to `jq -s` (branch on `has("lt")`). Eligible: not NCAAB, tight, 0.90+. Player key `.l|split(":")[0]|split("-")[2]`.
   ```
   def take($L): reduce .[] as $r ({s: 0, sel: [], seen: {}}; if .s >= $L or .seen[$r.pk] then . else (.s += (0 - ($r.a|log)) | .sel += [$r] | .seen[$r.pk] = true) end) | if .s >= $L then .sel else null end;
   ```
   Orders: `sort_by([(0 - .a), (0 - .kh)])`, `sort_by([(0 - .kh), (0 - .a)])`, `sort_by([.a, (0 - .kh)])`; targets `5|log` and `20|log`; keep slates where all three reach the target. Golden, NO legs: 18 slates at 5x, misses per ticket 1.8889 / 1.2778 / 1.2778; 16 slates at 20x, 3.75 / 2.8125 / 2.625; paired κ-first minus highest-ask −0.6111 (0.3443) and −0.9375 (0.5662).
7. **Mid against a flat shift (2.6).** `R/CLA-103_scripts/wf_trk_ask.jsonl`, fields `a`, `m`, `ps` (walk-forward prior shift), width `2 * (a - m)`. Golden: n 7,120; Brier 0.062 / 0.06188 / 0.062; mid minus `ps` −0.00012 (0.00006).
8. **Placed classes (3).** `R/CLA-175_scripts/tl.jsonl`, unique by `[d, m, s]`, 0.90+, class `cls` with `TAIL` split by side, period cut at `2026-12-26`. Golden: to Dec 25 n 3,060, hit 0.9232; Dec 26 n 195, hit 0.9282; protected floors 275 at 0.88 and 124 at 0.9032.
9. **Protected-floor twin join (4).** `cat R/CLA-171_scripts/plc_cls.jsonl R/CLA-171_scripts/dec26_legs.jsonl R/CLA-171_scripts/trk_dec26_yes.jsonl R/CLA-090_scripts/legs_fl.jsonl | jq -c -n`, one `reduce inputs`: rows with `trk` or with `tk` and `lm` (YES side) fill a twin lookup keyed by ticker; rows with `cl == "A_PROT_YES"` and `a >= 0.90 and a < 1` are the legs; twin key `.t|sub("PROT-"; "-")`; keep twin mid in (0.5, 0.999); `unique_by([.d, .t])`. Golden: 374 legs, 241 joined, 210 hits; twin mid 0.90+ 125 of 135; below 106 with 85 hits; hit minus twin mid −3.2 (0.8).
10. **Tickets (5.1, 5.3).** `R/CLA-175_scripts/tl.jsonl`, `group_by(.tk)`, core sports only. Golden: 560 tickets, $1,488.34; misses 0 / 1 / 2 / 3+ = 10 / 40 / 49 / 461. Near-certain replay at cut `$c`: a ticket wins under the rule when it has no miss on a leg with null ask or ask below `$c`; payout `contracts * product(ask of the removed legs)`. Golden: 17 / 15 / 11 winners and $477.15 / $461.08 / $311.07 at 0.95 / 0.97 / 0.98.
11. **One-miss settlement (5.2).** `R/CLA-079_scripts/obs.jsonl`, `select(.src == "fill" and .outcome.lg_complete == true)`, group by `outcome.lg_n_miss`. Golden: 10 / 33 / 426 fills, won 10 / 0 / 0. Ledger: `grep -o -E "KXMVE[A-Z0-9]+-" data/real_kalshi_combos.jsonl | sort | uniq -c` gives 4,378 and 192; `grep -h -E "protected_picks_count" ... | jq -c` shows count equal to the number of `PROT` tickers on all 29 rows.
12. **Same-day anchor (6).** CLA-176 program 1 unchanged, then for each test row the earlier same-day rows (`ts` strictly smaller, same region, other ticker) give `anc = sum(e) / (n + 1)`. Golden: 255 rows, 16 days, error 0.547 / 0.286; anchored at 20x+ without GB-145 rows 161 rows, 0.354 against 0.248, better on 13 of 15 days.

## Traps

- `CLA-175_scripts/tl.jsonl` keys tickets on the short id, so it has 522 tickets to Dec 25 where the CLA-176 table has 527; legs and misses match.
- Three Dec 15 no-miss fills carry `won: true` and zero revenue in `obs.jsonl`. Face payout of the ten winners is $201.41, recorded revenue $58.56.
- The ledger's `protected_picks` flag marks `*PROT` legs. It is not evidence of the one-miss collection.
- The as-of panel has no width filter, so its `L1_INEFF` rows are mostly wide quotes; compare with program 3 before quoting a level.
- The Dec 26 tracked panel was graded from box scores by a model round, not from Kalshi settlement.
- Twin quotes in program 9 are last pre-game quotes and can post-date placement.
