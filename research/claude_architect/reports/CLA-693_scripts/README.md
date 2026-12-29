# CLA-693 scripts: CLA-651 follow-through, pass 2

Report: `../cla-693_walk_forward_validation_follow_through_on_report_cla_651_liv.md`. Research only: no SQLite database was opened, no order, RFQ or production edit was made, and no result for a game on or after Dec 27, 2026 was read. `python3` was refused in this runner, so every pass is one inline `jq` program and `cla693_gate_v2_delta.py` is an **unexecuted** port (it has a `_self_check()` to run first).

`R` = `/workspace/master-betting/research/claude_architect/reports`. When pasting, write it out in full; the runner refuses shell variables.

## Inputs (all reused, no new extracts)

| File | Rows used | Dates | Used in |
|---|---:|---|---|
| `R/CLA-685_scripts/e685.jsonl` (tracker legs, first/last pre-tip quote `m0`/`m1`, tight flags `ok0`/`ok1`) | 7,795 at `m1` 85–99.5¢, tight both | Dec 3–26 | B1, B1b, B1c, B6 |
| `R/CLA-638_scripts/live_sides.jsonl` (in-game Kalshi spread/total sides) | 2,062 first obs at mid 85–99.5¢ | Dec 9–13 | B2, B2b |
| `R/CLA-641_scripts/pl_join.jsonl` (placed ticket-legs joined to the nearest tracker quote) | 3,025 with ask ≥ 0.85 | Dec 3–25 | B3, B3b |
| `R/CLA-641_scripts/tl_lead.jsonl` (all placed ticket-legs with lead to start, *PROT flag) | 1,305 *PROT YES legs; 213 settled tickets | Dec 1–25 | B4, B5 |
| `R/CLA-685_scripts/tickets.jsonl` (stake, `pay`, misses) | 213 settled | Dec 1–25 | B5 |
| `data/prewarm_pool/latest_pool.json` (Dec 28 04:31 PT, quotes only) | 171 legs | — | defect D2 count |
| `research/live_game/capture/2026-12-1{6},2026-12-21.jsonl` | schema count only | Dec 16, 21 | S651-1 data check |

## Programs (exact bodies)

Shared helpers (pasted into each program):
```
def r3: .*1000|round/1000; def r5: .*100000|round/100000; def se(f): (map(f) | add/length) as $mu | (group_by(.g) | map(map(f - $mu) | add | .*.) | add | sqrt) / length;
```

**B1. `p_use` rule (min of selection and current mid) vs current mid** → `b1_puse_rule.jsonl`
```
jq -s -c '<helpers> def st: {n:length, games:(map(.g)|unique|length), hit:(map(.y)|add/length|r3), m1:(map(.m1)|add/length|r3), pu:(map(.pu)|add/length|r3), r_m1:(map(.y-.m1)|add/length|r3), se_m1:(se(.y-.m1)|r3), r_pu:(map(.y-.pu)|add/length|r3), se_pu:(se(.y-.pu)|r3), br_m1:(map(pow(.y-.m1;2))|add/length|r5), br_pu:(map(pow(.y-.pu;2))|add/length|r5), dbr_x1e4:(((map(pow(.y-.pu;2)-pow(.y-.m1;2))|add/length))*10000|.*100|round/100), se_dbr_x1e4:(se(pow(.y-.pu;2)-pow(.y-.m1;2))*10000|.*100|round/100)}; map(select(.ok0 and .ok1 and .m0 != null and .m1 >= 0.85 and .m1 <= 0.995) | . + {pu:([.m0,.m1]|min), rc:(if (.m1-.m0) >= 0.0199 then "R_up" elif (.m1-.m0) <= -0.0199 then "R_down" else "R_flat" end), band:(if .m1 < 0.90 then "b85_90" elif .m1 < 0.95 then "b90_95" else "b95_995" end)}) | [ ({grp:"ALL"} + st), (group_by(.rc)|map({grp:("rc:"+.[0].rc)} + st)[]), (group_by(.band)|map({grp:("band:"+.[0].band)} + st)[]), (group_by([.band,.rc])|map({grp:("band_rc:"+.[0].band+"/"+.[0].rc)} + st)[]), (group_by(.cls)|map(select(length >= 100))|map({grp:("cls:"+.[0].cls)} + st)[]), (map(select(.rc=="R_up"))|group_by(.cls)|map(select(length >= 30))|map({grp:("cls_up:"+.[0].cls)} + st)[]), (group_by([.h,.rc])|map({grp:("half_rc:"+.[0].h+"/"+.[0].rc)} + st)[]) ] | .[]' R/CLA-685_scripts/e685.jsonl > R/CLA-693_scripts/b1_puse_rule.jsonl
```
Check: ALL n 7,795 / 697 games; R_up n 796, hit 0.905, m1 0.903, pu 0.873, dbr +12.63 (SE 7.57) ×10⁻⁴; ncaab_total_yes dbr +7.98 (SE 1.97).

**B1b. Walk-forward rise weight** (`p = m1 − w·max(0, m1 − m0)`, expanding window, test dates from Dec 10, ridge 0.02) and the fixed min arm → `b1b_wf_rise_weight.json`
```
jq -s -c 'def clip: if . < 0.01 then 0.01 elif . > 0.995 then 0.995 else . end; map(select(.ok0 and .ok1 and .m0 != null and .m1 >= 0.85 and .m1 <= 0.995) | . + {r:([(.m1-.m0),0]|max), e:(.y-.m1)}) | . as $A | ($A|map(.d)|unique|map(select(. >= "2026-12-10"))) as $D | [ $D[] as $d | ($A|map(select(.d < $d))) as $tr | ($A|map(select(.d == $d))) as $te | (($tr|map((0-.r)*.e)|add)/(($tr|map(.r*.r)|add)+0.02)) as $w | {d:$d, w:$w, n:($te|length), nup:($te|map(select(.r >= 0.0199))|length), bm:($te|map(.e*.e)|add), bw:($te|map(((.m1 - $w*.r)|clip) as $p | ($p-.y)*($p-.y))|add), bmin:($te|map(([.m0,.m1]|min) as $p | ($p-.y)*($p-.y))|add)} ] as $R | ($R|map(.n)|add) as $N | {N:$N, dates:($R|length), nup:($R|map(.nup)|add), w_first:$R[0].w, w_last:$R[-1].w, w_range:[($R|map(.w)|min),($R|map(.w)|max)], brier_m1:(($R|map(.bm)|add)/$N), brier_wf:(($R|map(.bw)|add)/$N), brier_min:(($R|map(.bmin)|add)/$N), d_wf_x1e4:((($R|map(.bw-.bm)|add)/$N)*1000000|round/100), se_wf_x1e4:((($R|map((.bw-.bm)*(.bw-.bm))|add)|sqrt)/$N*1000000|round/100), dates_wf_worse:($R|map(select(.bw > .bm))|length), d_min_x1e4:((($R|map(.bmin-.bm)|add)/$N)*1000000|round/100), se_min_x1e4:((($R|map((.bmin-.bm)*(.bmin-.bm))|add)|sqrt)/$N*1000000|round/100), dates_min_worse:($R|map(select(.bmin > .bm))|length), dates_min_better:($R|map(select(.bmin < .bm))|length)}' R/CLA-685_scripts/e685.jsonl > R/CLA-693_scripts/b1b_wf_rise_weight.json
```
Check: N 6,427 over 15 dates; w 0.56 → −0.09; WF arm +0.36 (SE 0.19), min arm +2.03 (SE 1.13) ×10⁻⁴, min worse on 11 dates, better on 3.

**B1c. Legs that rose into 90¢+** → `b1c_cross_into_90.jsonl`: filter `ok0 and ok1 and m1 in [0.90, 0.995]`; groups `m0 < 0.90`, `a0 < 0.90 and a1 >= 0.90`, `m0 >= 0.90`, and `m0 < 0.90` by sport; stats n, games, hit, m0, m1, a1, `y − m1` (cluster SE), `y − a1`, by half. Check: rose into 90 n 337 / 165 games, hit 0.920 vs m1 0.908.

**B1d. Cross-check with CLA-689 S689-1** → `b1d_s689_crosscheck.jsonl`: `ok0`, `m0` in [0.90, 0.99], `m1 − m0 ≥ 0.0199`, grouped by sport × `ok1`; `y − m1` (cluster SE), `y − m0`, by half and Dec 22+. Check: NBA tight n 163 / 74 games, hit 0.908 vs m1 0.943.

**B2. Ask premium by regulation clock for 85%+ in-game sides** → `b2_late_clock_85plus.jsonl`
```
jq -s -c '<helpers> map(select(.y != null and .mid >= 0.85 and .mid <= 0.995 and .sr != null and .sr > 0 and .a != null and .b != null) | . + {cb:(if .sr > 600 then "a_gt10m" elif .sr > 300 then "b_5to10m" elif .sr > 180 then "c_3to5m" elif .sr > 60 then "d_1to3m" else "e_last60s" end)}) | sort_by(.t) | group_by([.tk,.s,.cb]) | map(.[0]) | [ (group_by([.l,.cb])[] | {l:.[0].l, cb:.[0].cb, n:length, games:(map(.g)|unique|length), miss_games:(map(select(.y==0)|.g)|unique|length), hit:(map(.y)|add/length|r3), mid:(map(.mid)|add/length|r3), ask:(map(.a)|add/length|r3), width_c:(map(.a-.b)|add/length*100|.*10|round/10), ask_minus_hit_pp:(map(.a-.y)|add/length*100|.*10|round/10), mid_res_pp:(map(.y-.mid)|add/length*100|.*10|round/10), se_pp:(se(.y-.mid)*100|.*10|round/10)}), (group_by(.cb)[] | {l:"ALL", …same fields…}) ] | .[]' R/CLA-638_scripts/live_sides.jsonl
```
**B2b**: same filter with `sr <= 180`, split by `wide = (a − b) > 0.0501`. Check: last 60 s, 22 of 38 sides wide.

**B3. cla651_v1 gate replay on placed legs** → `b3_placed_gate_rows.jsonl` (row file) and verdict table
```
jq -c 'select(.hit != null and .a != null and .a >= 0.85) | ((.ser|test("GAME|SPREAD|TOTAL"))|not) as $prop | (if .mnow != null and .mfirst != null then ([.mfirst,.mnow]|min) else .mnow end) as $p651 | (if .sp == "cbb" then "G0_NCAAB" elif ($prop and .s == "yes") then "G0_UNPROT_YES" elif (.lead != null and .lead < 0) then "G1_IN_PLAY" elif (.mnow == null) then "NO_QUOTE" elif ((.wnow // 1) > 0.0501 or (.mnow - (.wnow // 1)/2) < 0.30) then "G3_WIDTH_BID" elif (.a >= 0.90 and $p651 < 0.90 and .mnow >= 0.90) then "FLOOR_RISE_ONLY" elif (.a >= 0.90 and .mnow < 0.90) then "FLOOR_MID_NOW" else "KEEP" end) as $v | {tk, m, s, sp, ser, g, d, a, hit, lead, mnow, mfirst, wnow, p651:$p651, prop:$prop, cls:(.sp + "_" + (if $prop then "prop" else (.ser|sub("^KX(NBA|NHL|NCAAMB)";"")) end) + "_" + .s), v:$v, h:(if .d <= "2026-12-14" then "H1" else "H2" end)}' R/CLA-641_scripts/pl_join.jsonl > R/CLA-693_scripts/b3_placed_gate_rows.jsonl
```
Verdict table: `group_by(.v)` with n, games, hit, ask, `hit − a` (cluster SE), by half, and `hit − mnow`. **B3b** (`b3b_gate_by_class.jsonl`): leg class (`NO_ceiling_prop`, `YES_prop_unprot`, `total`, `spread`, `moneyline`) × KEEP/BLOCK_any, and ask band × KEEP/BLOCK_any by half. Check: KEEP n 1,420 / 111 games, hit 0.914 vs ask 0.895.

**B4. *PROT YES floors by ask band × phase** → `b4_prot_floor_phase.jsonl`: `tl_lead.jsonl`, `prot and s == "yes"`, ask band (<0.90, 0.90–0.96, ≥0.96) × phase (`lead < 0` in play, `lead ≥ 0` pregame, null). Check: ≥0.96 pregame 109 of 109.

**B5. Ticket replay** → `b5_ticket_replay.jsonl`, `b5b_clean_tickets.json`: join `tickets.jsonl` (rows with `pay`) to `tl_lead.jsonl` legs by `tk` with `reduce inputs`; a ticket is FLAGGED if any leg is NCAAB, an unprotected YES prop, a *PROT YES under 96¢ (or with no ask), or in play at fill. Price-implied win probability per ticket = `stake / pay`; the exact Poisson-binomial tail is computed with a `reduce` convolution. Check: CLEAN 20 tickets, 3 won vs 0.67 implied (P(≥3) 0.023); FLAGGED 193, 2 won vs 7.88. `b5b_clean_tickets.json` lists the 20 clean tickets; its `imp` (product of leg asks) and `pb` fields are **invalid** because 178 of their legs have no recorded ask (`a // 1`). Use the `stake / pay` figures in `b5_ticket_replay.jsonl`.

**B6/B6b. Dabble 16 by p_use rule** → `b6_dabble16_puse.json`, `b6b_dabble16_paired.json`: per date (≥ 200 tracker legs, or ≥ 120 for B6b), tight last quote, `m1` in [0.80, 0.97], best leg per game by score, top 16. Arms A score `m1`; B score `min(m0, m1)`; C = A with G7 floor 0.92; D = B with G7. Check: A 297 hits, B 299 over 19 slates; C identical to A.

## Prototype

`cla693_gate_v2_delta.py`: corrections D1–D5 and flag F1 against `../CLA-651_scripts/cla651_verdict_gate.py`. Unexecuted; run `python3 cla693_gate_v2_delta.py` (self-check only) once python is allowed.
