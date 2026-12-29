# CLA-733 scripts (failure-mode and post-mortem review of CLA-707, pass 2)

Every number in the report comes from the inline `jq` programs below, run on read-only extracts made by earlier briefs. No SQLite database was opened. No result for a game on or after Dec 27, 2026 was read: graded panels end Dec 26, and the Dec 26–28 pool rows (`CLA-707_scripts/v3_legs.jsonl`) carry quotes and clocks only. `python3` needs approval in this runner, so `cla733_postmortem.py` has **not been executed**; its self-test cases are small hand-checked fixtures plus constants copied from the jq outputs.

`R` = `/workspace/master-betting/research/claude_architect/reports`.

## Inputs

| Short name | Path | Rows | Built by |
|---|---|---|---|
| A1 | `R/CLA-696_scripts/a1_legs.jsonl` | 9,761 graded ticket-legs, 263 tickets, Dec 1–25, with CLA-696 gate action and class | CLA-696 |
| A3 | `R/CLA-696_scripts/a3_tickets.jsonl` | ticket array: win, fill price `P` | CLA-696 |
| HZ | `R/CLA-648_scripts/hz648.jsonl` | graded tight quotes 90–99c, Dec 3–26; `h=="L"` = last pre-tip | CLA-648 |
| FILLS, TLL | `R/CLA-641_scripts/fills_rows.jsonl`, `tl_lead.jsonl` | 230 fills; 9,761 ticket-legs | CLA-641 |
| V3 | `R/CLA-707_scripts/v3_legs.jsonl` | 24,577 pool rows with gate v3 action | CLA-707 J1 |

## Outputs and programs

**T1 `t1_pruned_dollar_cf.json` — pruned-ticket dollar counterfactual (v2 = CLA-696 gate as replayed, v3 = same minus player NO ceilings).** Markup table = CLA-707 §3.5 leg-count means; fill price capped at 0.995.

```
cat R/CLA-696_scripts/a3_tickets.jsonl R/CLA-696_scripts/a1_legs.jsonl | jq -s -c 'def mk($n): if $n<=6 then -0.006 elif $n<=12 then 0.151 elif $n<=26 then 0.385 elif $n<=50 then 0.577 else 1.020 end; def prod(f): reduce .[] as $x (1; . * ($x|f)); (.[0] | map({key:.tk, value:.}) | from_entries) as $T | (.[1:] | map(select(.a!=null)) | group_by(.tk)) as $G | [ $G[] | . as $L | $T[$L[0].tk] as $t | select($t != null and $t.win != null) | ["v2","v3"][] as $g | ($L | map(select(.ok and ($g=="v2" or .cls != "prop_no_ceiling")))) as $K | ($K|length) as $n | (if $n>0 then ($K|prod(.a)) else null end) as $pa | (if $n>0 then ([($pa*((mk($n))|exp)),0.995]|min) else null end) as $ps | (if $n>0 then ($K|map(.hit // 0)|min) else null end) as $kw | {g:$g, tk:$t.tk, d:$t.d, nl:$t.nl, win:$t.win, P:$t.P, n:$n, pa:$pa, ps:$ps, kw:$kw, rem_miss:(...), rem_hit:(...), kmiss:(...)} ] | group_by(.g) | map(... summary: pruned_n, pruned_wins, pruned_exp_ask, rescued, ret_mk_table, ret_mk0, ret_mk045, exp_ret_mk_table, by_n ...)' > R/CLA-733_scripts/t1_pruned_dollar_cf.json
```

The elided parts are plain `map(select(...))|length` counts and `add/length` means, one per output field name (for example `rem_miss` counts the removed legs with `hit==0`, and `ret_mk_table` = Σ kw/ps ÷ pruned tickets). The z and half splits come from a second pass over the same join: z = (Σ win − Σ Π ask) / √Σ Π ask (1 − Π ask).

**T2 `t2_rho_tiebreak.json` — rho terciles and the within-unit pick test.** HZ filter: `h=="L"`, 0.90 ≤ ask < 1, bid ≥ 0.30, width ≤ 4c, graded, 0 < mid ≤ ask. Unit = game + player token (ticker field 3) for props, game + `GL` for game lines. In each unit with ≥ 2 legs, R = min rho, M = max mid. z_diff is game-clustered on (y_M − y_R).

```
jq -s -c 'def rho: ((.a/.mid)|log)/((1/.a)|log); def un: (.l|split(":")[0]|split("-")) as $p | (if (.se|test("SPREAD|TOTAL|GAME")) then .g+"|GL" else .g+"|"+$p[2] end); map(select(.h=="L" and .a>=0.90 and .a<1 and .b>=0.30 and .w<=4 and .y!=null and .mid>0 and .mid<=.a)) | map(. + {r:rho, u:un, nc:(.sp=="cbb" or .sp=="ncaab")}) | {n:length, rho_terc:(...), unit_pick:(group_by(.u)|map(select(length>=2)) | map({R:min_by(.r), M:max_by(.mid), nc:.[0].nc, g:.[0].g}) | map(select(.R.l != .M.l)) as $D | {units_multi:length, differ:($D|length), mid_R, mid_M, hit_R, hit_M, z_diff, lnmult_gain_R, ev_gain_R, non_ncaab})}' R/CLA-648_scripts/hz648.jsonl
```

**T3 `t3_markup_by_class.json` — RFQ markup on leg-class shares.** y = ln(P / Π ask) per fill; X = [1, ln n, f_prot, f_gl_no, f_gl_yes, ln maxg] (M1), plus f_ncaab (M2). The baseline class is non-protected player props. OLS by Gauss-Jordan inverse; SEs are classical and date-clustered (G/(G−1) factor). "Pregame" = no leg with lead < 0 and fill `live == 0`. The join is FILLS.mve = TLL.tk (196 of 230 fills join, all with matching leg counts).

**T4 `t4_dabble16_graded.json`, `t4b_dabble_selected_legs.json` — graded Dabble-16 replay.** Per date, from HZ last pre-tip tight legs with mid ≥ 0.90: take the best-mid leg per unit, then at most `cap` legs per game, then the top 16 by mid. Variants: all sports versus no NCAAB, cap 1 versus cap 2. Only full 16s are scored. z_legs is clustered by slip.

**T5 `t5_d6_fill_repricing.json` — CLA-707 relaxation sets repriced with the T3 markup model.** S0/S1b/S2 are rebuilt exactly as CLA-707 J3 does (2–720 verified minutes, bid ≥ 0.30). Then fill_est = posted / exp(−0.452 + 0.131 ln n + 0.324 ln maxg − 0.038 f_prot + 0.077 f_no + 0.106 f_yes).

**T6 `t6_prop_no_core_two_sided.json` — the player NO ceiling legs that CLA-696 passed and v3 blocks.** These are the unique (market + side) A1 legs with `act=="CORE_OK" and cls=="prop_no_ceiling"`, giving hit versus ask, game-clustered, by half, series and ask band. The file also has the v3-kept unique legs by class.

**T7 `t7_non_ncaab_top_band.json` — non-NCAAB 93c+ mid calibration by band, sport and side.** It adds the NBA 97c+ split by half and by series.

**T8 `t8_near_miss_attribution.json` — losing tickets by miss count.** It records the class of the miss on one-miss tickets and the tickets whose every miss is a v3-blocked class.

```
jq -s -c 'map(select(.hit!=null)) | group_by(.tk) | map({tk:.[0].tk, nm:(map(select(.hit==0))|length), miss:(map(select(.hit==0))|map(.act+"|"+.cls))}) | map(. + {v3blk:(.miss|map(test("ANCHOR_OK|BOOSTER_OK|CORE_OK.game")|not)|all), v2blk:(.miss|map(test("ANCHOR_OK|BOOSTER_OK|CORE_OK")|not)|all)}) | {tickets:length, by_nm:(group_by([.nm,4]|min)|map({nm:([.[0].nm,4]|min), n:length})), one_miss:(map(select(.nm==1))|map(.miss[0])|group_by(.)|map({k:.[0],n:length})|sort_by(-.n)), any_miss:(map(select(.nm>=1))|length), all_miss_v3_blocked:(map(select(.nm>=1 and .v3blk))|length), all_miss_v2_blocked:(map(select(.nm>=1 and .v2blk))|length)}' R/CLA-696_scripts/a1_legs.jsonl
```

**G1 — gate-twin coverage check.** This groups V3 by action, leg type, protection and side. The pools hold no unprotected or player-NO props, so CLA-707's jq twin J1 never exercised its missing `BLOCK_UNPROT_YES` / `BLOCK_PROP_NO_CEILING` rules.

## Prototype

```
python3 -I cla733_postmortem.py --selftest     # expect PASS
```

Entry points:

- `pick_in_unit`: accuracy-first, with a rho tie-break inside 0.5c.
- `markup_log` / `fill_mult_est`: the T3 model, plus rung reachability at posted and at fill.
- `pruned_counterfactual`: two-sided, schema `cla733.postmortem.v1`.
- `dabble16`: returns OK_16 or SHORT and never pads; it also reports an NBA 97c+ shrink.
