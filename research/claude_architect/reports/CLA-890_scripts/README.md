# CLA-890 scripts: CLA-793 rules crossed with live phase, sharp feeds and fills (pass 3)

Claude Architect Worker 8, 2026-12-30, 02:58–03:30 AM PT. Supports `../cla-890_live_and_sharp_market_integration_follow_through_on_report_c.md`.

Every number comes from single-line inline `jq` with absolute paths. `python3 -c` needed approval in this runner, so nothing here is Python-executed and there is no Python port. I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app, made no network call, order or RFQ, and edited no production file.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `A` = `/workspace/master-betting/research/loss_autopsy/legs_all.jsonl`. Type the paths in full: the runner refuses shell variables.

**Seal.** Outcomes are read only for games on or before 2026-12-26. `legs873.jsonl` ends Dec 26 and holds no sealed ticker. The `legs_all` join filters `.date < "2026-12-27"` and drops tickers matching `26DEC2[789]|26DEC3`. `replay882.jsonl`, `fl.jsonl` and `tk.jsonl` (Dec 23–29 fills) are used for clocks, quotes, phase, stamps and fill multiples only; they carry no result field.

## Trap: the price column

`legs873.jsonl` field `p_c` (= `p_leg_c`, CLA-806's gate price) is **not the fill ask**. It is lower than the fill ask on 7,760 of 7,905 pregame rows (85.6c against 87.9c) and 978 of 982 in-play rows (82.3c against 88.1c), and it holds 0.50 placeholders. The first pass of Q1–Q5 ran on it and was discarded. `t890.jsonl` still carries that price (field `p`); `j890b.jsonl` replaces `p` with the fill ask and keeps the old value as `pgate`. **Use `j890b.jsonl` and `tk890.jsonl`.**

## Files

| File | Rows | What |
|---|---:|---|
| `t890.jsonl` | 10,953 | `legs873` rows tagged: week `w`, phase group `pg` (PRE/LIVE/UNK), bucket `ph`, player key `pk`, total-family key `tf`, flags on the gate price (intermediate) |
| `j890.jsonl` | 10,953 | `t890` + fill ask from `legs_all` as `p` (null when unmatched), `pgate`, `ya` |
| `j890b.jsonl` | 10,953 | `j890` with `prot_lt96` / `prot96` recomputed on the fill ask. **Analysis input** (9,140 rows have `p`) |
| `tk890.jsonl` | 277 | One row per ticket: legs, misses, expected misses, claimed, rule counts, live counts, `clean3`, `clean4`, `complete`, `lv` |
| `q1_ticket_clean_x_live.json` | | Report §3: ticket cells |
| `q2_leg_rule_x_phase.json` | | Report §2, §7: leg cells |
| `q3_xb1_total_family_x_live.json` | | Report §6.1–6.2 |
| `q4_ticket_rescue_placebo.json` | | Report §3: rescue against placebo |
| `q5_wf_offset_rule_x_phase.json` | | Report §5 |
| `q6_forward_compliance_census.json` | | Report §9.1 (no outcomes) |
| `q7_forward_staleness_by_rule_class.json` | | Report §9.2 (no outcomes) |
| `q8_dabble_d3x_early_vs_final.json` | | Report §8 |
| `q9_w4_clean_drilldown.json` | | Report §4 |
| `q10_prot96_exact_and_live_by_week.json` | | Report §2, §6.2, §7 |
| `q11_fill_eff_stacked_total_rungs.json` | | Report §6.3 (no outcomes) |
| `shadow890_tickets.jsonl` | 173 | `cla890.rule_live_ticket.v1` rows for Dec 23–29 fills; outcome fields null |
| `multiple_testing_ledger.jsonl` | 11 | Looks taken this pass |

## Shared helpers

Game-clustered leg cell (gap = mean(y − p), z = Σr / sqrt(Σ_g (Σ_{i∈g} r_i)²)):
```
def st: length as $n | (map(.y - .p)|add) as $sr | (group_by(.game)|map((map(.y - .p)|add) | . * .)|add) as $vg | {n: $n, g: (map(.game)|unique|length), hit: (map(.y)|add / $n * 1000|round / 10), p: (map(.p)|add / $n * 1000|round / 10), gap: ($sr / $n * 1000|round / 10), z: (if $vg > 0 then ($sr / ($vg|sqrt) * 100|round / 100) else null end), br: (map((.y - .p) * (.y - .p))|add / $n * 10000|round / 10000)};
```
Leg dedup used by Q2, Q3, Q5, Q10: `group_by(.d + "|" + .leg + "|" + .pg) | map(min_by(.T))` after `select(.p != null)`.

Ticket cell:
```
def ts: length as $n | (map(.miss - .exp)) as $D | ($D|add / $n) as $m | ((($D|map((. - $m) * (. - $m))|add) / ([($n - 1), 1]|max)) | sqrt) as $sd | {tix: $n, legs: (map(.n)|add / $n * 10|round / 10), miss: (map(.miss)|add / $n * 100|round / 100), exp: (map(.exp)|add / $n * 100|round / 100), ratio: ((map(.miss)|add) / (map(.exp)|add) * 1000|round / 1000), zt: (if $sd > 0 then ($m / ($sd / ($n|sqrt)) * 100|round / 100) else null end), claimed: (map(.claimed)|add * 100|round / 100), won: (map(select(.won))|length)};
```

## Build programs (as run)

### t890 (tags)
```
jq -c 'def wk: if .d < "2026-12-08" then 1 elif .d < "2026-12-15" then 2 elif .d < "2026-12-22" then 3 else 4 end; (.leg|split(":")[0]) as $tk | ($tk|split("-")) as $s | {ticket, d, w: wk, leg, game, sport, cls, p: (if .p_c != null then (.p_c / 100) else null end), y, lead2, ph, pg: (if .lead2 == null then "UNK" elif .lead2 < 0 then "LIVE" else "PRE" end), prot_lt96: (.prot_yes and (.p_c != null) and (.p_c < 96)), prot96: (.prot_yes and (.p_c != null) and (.p_c >= 96)), ncaab, pk: (if (.cls|test("PROP|PROT")) then (.game + "|" + ($s[2] // "")) else null end), tf: (if ($s[0]|test("TOTAL")) then .game else null end), ser: $s[0], dm2, w_c, age, T, clk}' R/CLA-873_scripts/legs873.jsonl > R/CLA-890_scripts/t890.jsonl
```

### j890 (fill-ask join) and j890b
```
cat A R/CLA-890_scripts/t890.jsonl | jq -n -c 'reduce inputs as $r ({A: {}, L: []}; if ($r|has("combo")) then (if ($r.ask != null and ($r.result == "hit" or $r.result == "miss") and $r.date < "2026-12-27" and $r.combo != null and ((($r.ticker // "")|test("26DEC2[789]|26DEC3"))|not)) then .A[($r.combo|split("-")[1]) + "|" + $r.ticker + ":" + $r.side] = {ask: $r.ask, y: (if $r.result == "hit" then 1 else 0 end)} else . end) else .L += [$r] end) | .A as $A | .L[] | ($A[.ticket + "|" + .leg] // null) as $a | . + {pgate: .p, p: ($a.ask // null), ya: ($a.y // null)}' > R/CLA-890_scripts/j890.jsonl
jq -c '. + {prot_lt96: (.cls == "PROT_FLOOR_YES" and .p != null and .p < 0.96), prot96: (.cls == "PROT_FLOOR_YES" and .p != null and .p >= 0.96)}' R/CLA-890_scripts/j890.jsonl > R/CLA-890_scripts/j890b.jsonl
```
Check: 9,140 matched; 0 rows where the `legs_all` grade disagrees with the panel `y`.

### tk890 (tickets)
```
jq -s -c 'group_by(.ticket) | map(unique_by(.leg)) | map(select(length >= 2)) | map(. as $L | {ticket: $L[0].ticket, d: $L[0].d, w: $L[0].w, n: length, np: (map(select(.p != null))|length), miss: (map(1 - .y)|add), exp: ((map(select(.p != null)|(1 - .p))|add) // 0), claimed: (((map(select(.p != null)|(.p|log))|add) // 0) | exp), won: ((map(.y)|min) == 1), n_prot_lt96: (map(select(.prot_lt96))|length), n_ncaab: (map(select(.ncaab))|length), dup_player: (map(select(.pk != null and (.ncaab|not))|.pk) | group_by(.) | map(select(length >= 2)) | length), dup_tf: (map(select(.tf != null and (.ncaab|not))|.tf) | group_by(.) | map(select(length >= 2)) | length), n_live: (map(select(.pg == "LIVE"))|length), n_unk: (map(select(.pg == "UNK"))|length), n_l020: (map(select(.ph == "L_0_20"))|length), miss_live: ((map(select(.pg == "LIVE")|(1 - .y))|add) // 0), exp_live: ((map(select(.pg == "LIVE" and .p != null)|(1 - .p))|add) // 0), miss_pre: ((map(select(.pg == "PRE")|(1 - .y))|add) // 0), exp_pre: ((map(select(.pg == "PRE" and .p != null)|(1 - .p))|add) // 0), miss_unk: ((map(select(.pg == "UNK")|(1 - .y))|add) // 0), exp_unk: ((map(select(.pg == "UNK" and .p != null)|(1 - .p))|add) // 0)} | . + {clean3: (.n_prot_lt96 == 0 and .n_ncaab == 0 and .dup_player == 0), clean4: (.n_prot_lt96 == 0 and .n_ncaab == 0 and .dup_player == 0 and .dup_tf == 0), complete: (.np == .n), lv: (if .n_live > 0 then "HAS_LIVE" elif .n_unk > 0 then "HAS_UNK" else "ALL_PRE" end)}) | .[]' R/CLA-890_scripts/j890b.jsonl > R/CLA-890_scripts/tk890.jsonl
```
Ticket tables use `select(.complete)` (222 of 277).

## Analysis programs

### Q1 (tickets)
`jq -s -c '<def ts> … map(select(.complete)) | {all: ts, by_clean: (group_by(.clean3)…), by_lv: (group_by(.lv)…), by_clean_lv: (group_by([.clean3, .lv])…), w4_clean_lv, w13_clean_lv, w4_by_clean, live_split (Σ miss_live, exp_live, miss_pre, exp_pre over tickets with n_live > 0), live_split_w4, live_split_clean, by_week_clean_live: (group_by([.w, .clean3, (.n_live > 0)])…), live_share_buckets: (n_live / n: 0, under 0.25, 0.25–0.75, 0.75+)}' tk890.jsonl`

### Q2 (legs)
`jq -s -c '<def st> map(select(.p != null)) | map(. + {stt: (if .ncaab then "BLOCK_NCAAB" elif .prot_lt96 then "BLOCK_PROT96" else "PASS" end), per: (if .w == 4 then "W4" else "W1_3" end)}) | <dedup> | {a_status_pg: group_by([.stt, .pg]), b_pass_ph: PASS by .ph, c_pass_pg_per, d_pass_cls_pg: PASS by [.cls, .pg], e_prot96_pg, f_pass_live_w, g_pass_pre_w, h_pass90_pg: PASS and p >= 0.9 by .pg, i_pass_cls_pg_w4, j_prot_lt96_ph, k_pass_ph_w4}' j890b.jsonl`

### Q3 (total-family)
Filter `select(.p != null and (.ncaab|not) and .tf != null)`, dedup, split `TAIL_TOTAL_NO` and `TOTAL_FLOOR_YES`. One per game: `group_by(.game)|map(max_by(.p))` (safest) or `min_by(.p)` (tightest), inside each phase group. Stacked games: `group_by(.game)|map(select(length >= 2))`, then count games where all rungs hit, all missed, or mixed.

### Q4 (rescue against a random-drop placebo; full body)
```
jq -s -c 'def pl($n; $k; $m): if $k < $m then 0 else reduce range(0; $m) as $i (1; . * (($k - $i) / ($n - $i))) end; group_by(.ticket) | map(unique_by(.leg)) | map(select(length >= 2 and all(.[]; .p != null))) | map(. as $L | ((map(select(.pk != null and (.ncaab|not))) | group_by(.pk) | map(sort_by(0 - .p) | .[1:] | map(.leg)) | add) // []) as $xp | ((map(select(.tf != null and (.ncaab|not))) | group_by(.tf) | map(sort_by(0 - .p) | .[1:] | map(.leg)) | add) // []) as $xt | map(.leg as $l | . + {r793: (.ncaab or .prot_lt96 or (($xp|index($l)) != null) or (($xt|index($l)) != null)), rlive: (.pg == "LIVE"), rxt: (($xt|index($l)) != null)}) | {w: .[0].w, n: length, m: (map(1 - .y)|add), k7: (map(select(.r793))|length), m7: ((map(select(.r793)|(1 - .y))|add) // 0), e7: ((map(select(.r793)|(1 - .p))|add) // 0), kl: (map(select(.rlive))|length), ml: ((map(select(.rlive)|(1 - .y))|add) // 0), el: ((map(select(.rlive)|(1 - .p))|add) // 0), kb: (map(select(.r793 or .rlive))|length), mb: ((map(select(.r793 or .rlive)|(1 - .y))|add) // 0), eb: ((map(select(.r793 or .rlive)|(1 - .p))|add) // 0), kx: (map(select(.rxt))|length), mx: ((map(select(.rxt)|(1 - .y))|add) // 0), ex: ((map(select(.rxt)|(1 - .p))|add) // 0), e: (map(1 - .p)|add)}) | def one($k; $m; $e): {legs: (map(.[$k])|add), miss: (map(.[$m])|add), exp: (map(.[$e])|add * 10|round / 10), rescued: (map(select(.m > 0 and .[$m] == .m))|length), placebo: (map(select(.m > 0) | pl(.n; .[$k]; .m))|add * 100|round / 100), kept_ratio: (((map(.m - .[$m])|add) / (map(.e - .[$e])|add)) * 1000|round / 1000)}; def agg: {tix: length, lost: (map(select(.m > 0))|length), legs: (map(.n)|add), miss: (map(.m)|add), exp: (map(.e)|add * 10|round / 10), r793: one("k7"; "m7"; "e7"), rlive: one("kl"; "ml"; "el"), both: one("kb"; "mb"; "eb"), xb1_extra: one("kx"; "mx"; "ex")}; {all: agg, w4: (map(select(.w == 4))|agg), w13: (map(select(.w != 4))|agg)}' R/CLA-890_scripts/j890b.jsonl
```
Extra legs: within a ticket, every leg beyond the highest-ask leg of a player (`pk`) or of a game's total family (`tf`). Placebo: probability that all m misses fall among k legs drawn at random from n.

### Q5 (walk-forward offsets; full body)
```
jq -s -c 'def cl: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; def dstat: length as $n | (map((.y - .pc) * (.y - .pc) - (.y - .p) * (.y - .p))) as $D | ($D|add / $n) as $m | (group_by(.game)|map((map((.y - .pc) * (.y - .pc) - (.y - .p) * (.y - .p) - $m)|add) | . * .)|add|sqrt / $n) as $se | {n: $n, g: (map(.game)|unique|length), d: ($m * 1000000|round / 1000000), z: (if $se > 0 then ($m / $se * 100|round / 100) else null end), gap: (map(.y - .p)|add / $n * 1000|round / 10), off: (map(.dl)|add / $n * 10000|round / 10000)}; map(select(.p != null and .pg != "UNK")) | map(. + {c: ((if (.ncaab or .prot_lt96) then "BLOCK" else "PASS" end) + ":" + .pg)}) | group_by(.d + "|" + .leg + "|" + .pg) | map(min_by(.T)) as $G | [ (2,3,4) as $k | ($G|map(select(.w < $k))) as $P | ($G|map(select(.w == $k))|group_by(.c)[]) as $T | ($T[0].c) as $c | ($P|map(select(.c == $c))) as $Q | ($Q|length) as $nq | (if $nq > 0 then ($Q|map(.y - .p)|add / $nq) else 0 end) as $dq | ($dq * $nq / ($nq + 300)) as $ds | $T[] | . + {dl: $ds, pc: ((.p + $ds)|cl), k: $k} ] as $X | {by_cell: ($X|group_by(.c)|map({k: .[0].c} + dstat)), by_cell_fold: ($X|group_by([.c, .k])|map({k: (.[0].c + ":W" + (.[0].k|tostring))} + dstat)), all: ($X|dstat)}' R/CLA-890_scripts/j890b.jsonl
```

### Q6 and Q7 (quote-only census on `R/CLA-882_scripts/replay882.jsonl`)
Q6: `group_by(.c) | map(unique_by(.leg_key))`, then per ticket: `prot_lt96` = `.is_prot and .side == "yes" and .ask != null and .ask < 0.96`; `ncaab` = `.sport == "ncaab"`; `dup_player` on `.player_key` among `.is_player` non-NCAAB legs; `dup_tf` on `.game` among non-NCAAB legs whose `.series` matches `TOTAL`; `inplay` = `.phase|test("INPLAY")`; `unk` = `.phase == "UNKNOWN"`. Grouped by slate.
Q7: slates from Dec 27, one row per `c|leg_key`, rule class `NCAAB` / `PROT96` / `PROT_LT96` / `TOTAL_FAMILY` / `LINE` (`SPREAD|GAME`) / `PLAYER_NO` / `STD_YES`; counts of `sharp_p != null`, `sharp_age_min == 0`, `inj_age_min <= 15`, `width_c <= 4`, `state_age_s != null`, and the `g4` values.

### Q8 (Dabble early against final; full body)
```
jq -s -c 'def gate0: (.w0 != null and .w0 <= 0.05 and .m0 >= 0.90 and .m0 <= 0.98 and .a0 < 0.98); def gate1: (.w1 != null and .w1 <= 0.05 and .m1 >= 0.90 and .m1 <= 0.98 and .a1 < 0.98); def build($cap): reduce .[] as $l ({P: [], C: {}}; if ((.P|length) < 16) and ((.C[$l.g] // 0) < $cap) then (.P += [$l] | .C[$l.g] = ((.C[$l.g] // 0) + 1)) else . end) | .P; def cap: ((map(.g)|unique|length) as $G | [3, ((16 / ([$G, 1]|max))|ceil)]|max); map(select(.s != "ncaab" and (.mk|startswith("player_")))) | group_by(.d) | map(. as $D | ($D|map(select(gate0))|group_by(.l|split("-")[2])|map(max_by(.m0))|sort_by(0 - .m0)) as $E | ($D|map(select(gate1))|group_by(.l|split("-")[2])|map(max_by(.m1))|sort_by(0 - .m1)) as $F | ($E|build($E|cap)) as $pe | ($F|build($F|cap)) as $pf | {d: $D[0].d, early: (if ($pe|length) == 16 then {slip: true, hits: ($pe|map(.y)|add), claimed0: ($pe|map(.m0|log)|add|exp * 1000|round / 1000), claimed1: ($pe|map(.m1|log)|add|exp * 1000|round / 1000), still_gate: ($pe|map(select(gate1))|length), fell_y: ($pe|map(select(gate1|not)|.y)), moved2c: ($pe|map(select(((.m1 - .m0) * 200|round) <= -4))|length), moved2c_y: ($pe|map(select(((.m1 - .m0) * 200|round) <= -4)|.y)), lead0_h: ($pe|map((.tip - .t0) / 3600)|add / 16 * 10|round / 10), lead1_h: ($pe|map((.tip - .t1) / 3600)|add / 16 * 10|round / 10), overlap: (([$pe[]|.l] - ([$pe[]|.l] - [$pf[]|.l]))|length)} else {slip: false} end), final: (if ($pf|length) == 16 then {slip: true, hits: ($pf|map(.y)|add), claimed1: ($pf|map(.m1|log)|add|exp * 1000|round / 1000)} else {slip: false} end)})' R/CLA-688_scripts/p688.jsonl
```
`t0/a0/b0/m0/w0` are a leg's first tracker quote and `t1/…/w1` its last pre-tip quote (CLA-688 README). The final build reproduces CLA-793 W4 (279/288 legs, 11 perfect slips of 18).

### Q9 (W4 clean drill-down)
`cat tk890.jsonl j890b.jsonl | jq -n -c 'reduce inputs as $r ({K: {}, L: []}; if ($r|has("clean3")) then (if ($r.complete and $r.clean3 and $r.w == 4) then .K[$r.ticket] = true else . end) else .L += [$r] end) | .K as $K | [.L[] | select($K[.ticket] == true)] | group_by(.ticket + "|" + .leg) | map(.[0]) | …'`: by date, ticket-weighted and unique-leg misses against Σ(1 − p) by class, and the missed legs ranked by copies.

### Q10
Exact `exp(Σ log ask)` for Protected YES ≥ 96c by phase; PASS in-play against pregame gap by week and by date; pregame total NO games split into single-rung and stacked.

### Q11 (fill pricing of stacked total rungs; no outcomes)
Join `CLA-884_scripts/tk.jsonl` (eff, live count) to `fl.jsonl` (legs) on `tag|tse`. Keep fills where every leg has an ask; de-duplicate by sorted leg set keeping the largest stake (removes top-ups). Extra rungs: within `series + game + side` for `TOTAL` series, every leg beyond the lowest ask. `lp = −Σ ln ask` (all legs), `S = −Σ ln ask` (extra rungs). Baseline OLS of `ln eff` on `lp` and `ln n` over fills with no extra rung and no in-play leg (closed-form two-regressor solution from centred sums). Residuals are then averaged for stacked pregame, non-stacked in-play and stacked in-play fills, and by date.

### Shadow stage (`shadow890_tickets.jsonl`)
Q6's per-ticket counts plus `n_wide` (`width_c > 4`), `n_no_quote`, `line_sharp`, `prot_inj_fresh`, `p_ticket_ask`, then:
`reasons` = `B_NCAAB`, `B_PROT_LT96`, `B_INPLAY`, `B_START_UNVERIFIED`, `R_DUP_ENTITY`, `R_DUP_TOTAL_FAMILY`, `Q_REQUOTE_WIDTH`, `H_INJURY_FETCH` (any Protected leg without an injury stamp ≤ 15 min); `verdict` = `BLOCK` if any `B_` reason, else `REBUILD` if any reason, else `PASS`; `action: "log_only"`, `would_place: false`, `miss: null`, `won: null`. No wave or slate ledger exists in this input, so `R_COPY_CAP` (XK8 plus the slate term) is not evaluated.

### Wave-family check for report §4
`cat tk890.jsonl R/CLA-873_scripts/legs873.jsonl | jq -n -c 'reduce inputs as $r ({K: {}, L: []}; if ($r|has("clean3")) then (if ($r.complete and $r.clean3 and $r.w == 4) then .K[$r.ticket] = true else . end) else (if .K[$r.ticket] == true then .L += [{ticket: $r.ticket, tag: $r.tag, leg: $r.leg, y: $r.y}] else . end) end) | .L | {tags: (group_by(.tag)|map({tag: .[0].tag, tickets: (map(.ticket)|unique|length), legs: length})), claxton_tags: (map(select(.leg|test("CHINCLAXTON9-10")))|map(.tag)|sort)}'`. Result: 18 tags in six families (`D26`, `D26W2`, `D26W2B`, `D26W3`, `D26W4`, `D26_COS089`); the most-copied leg sits on at most 2 tickets per family.

## Traps met this pass

- **Gate price is not the ask** (above). Check any borrowed panel's price column against `legs_all.ask` before computing a gap.
- `legs_all.combo` is the full combo ticker; the panel's `ticket` is its second dash-separated segment.
- Process substitution `<(…)` is refused; write intermediate files.
- `.x // []` after a pipe binds only the last term: write `((… | add) // [])`.
- A ticket-weighted miss ratio on one slate can be driven by a handful of copied legs (report §4). Report the unique-leg ratio and the copy count beside it.
- `replay882` Dec 29 rows include NCAAB legs with no start field (408 of 683 unique ticket-legs).
