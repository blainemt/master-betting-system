# CLA-458 scripts and extracts (booster-engine blueprint post-mortem)

All numbers in the report come from inline `jq` programs run from `/workspace/master-betting` on Dec 27, 2026. `python3` was refused in this parallel runner, so `cla458_booster_postmortem.py` is an **unexecuted** port of the same logic. No SQLite database was opened. No game dated Dec 27, 2026 or later was read.

| File | Built from | Contents |
|---|---|---|
| `tk458.jsonl` | `CLA-452_scripts/tickets.jsonl` (itself from `research/loss_autopsy/legs_all.jsonl`) | 224 placed Kalshi tickets (Dec 1–25), graded legs only, each leg `{t, sp, sd, a, y, c, g, ser}`; `c` is the blueprint component; `priced` marks tickets where every leg has an ask (215) |
| `res_cf_rules.jsonl` | `tk458.jsonl` | Two-sided rule replay R0–R16: tickets kept, vetoed hits (passed winners), vetoed misses, clean tickets, ≤1-miss tickets, expected clean at ask, rho = clean ÷ expected, z, return per $1 at the posted multiple, median multiple, early/late split. Tickets emptied by a rule are dropped |
| `res_cf_copycap.jsonl` | `tk458.jsonl` | R8 with a copy cap of 1 (first ticket in file order keeps the leg) and with the NFL rushing / NHL assists NO veto |
| `res_unique_wf.jsonl` | `CLA-295_scripts/wf_plc.jsonl` (`kind=="leg"`, ask 0.80–0.99) | Unique placed legs Nov 8–Dec 26 by component: hit, ask, hit−ask, game-clustered z, Brier at ask, Brier of an expanding-window per-component haircut (`brier_wf`, ≥50 earlier legs), early (≤ Dec 15) and late halves, ask ≥ 0.85 subset |
| `res_no_ceiling_by_series.jsonl` | same | NO ceilings (non-PROT prop NO, ex-NCAAB) by series with ≥30 legs, halves and ask ≥ 0.95 |
| `res_offered_nfl_tails.jsonl` | `CLA-269_scripts/eng_legs_panel.jsonl` | Offered (placed or not) NFL team-tail sides at ask 0.80–0.98, width ≤ 5c: hit vs mid by class and band |
| `res_fill_by_share.json` | `tk458.jsonl` joined to `data/real_kalshi_combos.jsonl` on `market_ticker` | 38 joined tickets: fill multiple ÷ posted multiple by booster share (confounded with posted size; see report §6) |

## Component map (jq `comp`)

```
def comp: (.t|split("-")[0]) as $s | if .sp=="ncaab" then "X_ncaab" elif ($s|test("PROT")) then (if .sd=="yes" then (if (.a//0)>=0.96 then "C6_prot96" else "C6_protlt96" end) else "C6_prot_no" end) elif ($s|test("TEAMTOTAL")) then (if .sd=="no" then "C1_tt_no" else "C1_tt_yes" end) elif ($s|test("TOTAL")) then (if .sd=="no" then "C1_total_no" else "C1_total_yes" end) elif ($s|test("SPREAD|WINMARGIN")) then (if .sd=="no" then "C1_spread_no" else "C1_spread_yes" end) elif ($s|test("GAME|ML")) then (if .sd=="yes" then "A_ml_yes" else "A_ml_no" end) elif .sd=="no" then "C2_no_ceiling" else "S_std_yes" end;
```

`res_unique_wf.jsonl` uses a coarser version (`C1_tailno` = total + team-total NO, `C1_floor_yes` = total + team-total YES, `A_anchor` = moneyline and spread YES).

## Programs

Build `tk458.jsonl`:
```
jq -c 'def comp: …; def gk: (.t|split("-")[1]); {tk,d,tag,n_missed,priced:(all(.legs[]; .a!=null)), legs:[.legs[]|select(.r=="hit" or .r=="miss")|{t,sp,sd,a,y:(if .r=="hit" then 1 else 0 end),c:comp,g:gk,ser:(.t|split("-")[0])}]}' research/claude_architect/reports/CLA-452_scripts/tickets.jsonl
```

Rule replay (`res_cf_rules.jsonl`): for each rule set, drop vetoed legs; keep tickets with at least one leg; `pa` = product of kept asks; clean = no kept miss; `rho = Σclean / Σpa`; `z = (Σclean − Σpa)/sqrt(Σ pa(1−pa))`; `ret_per_1 = Σ_{clean} 1/pa ÷ tickets`. Veto keys: `prot` (C6_protlt96), `ncaab`, `std` (S_std_yes), `spread` (C1_spread_no), `anch` (moneyline and spread YES), `n98` (NO ceiling ask ≥ 0.98), `rush` (KXNFLRSHYDS NO ask < 0.95), `nlt85` (NO ceiling ask < 0.85), `tail` (total and team-total NO; placebo). The full single-line program is reproduced in the Python port's `replay()`; the jq body is:

```
def veto($r): . as $l | ($r|map(. as $k | if $k=="prot" then ($l.c=="C6_protlt96") elif $k=="ncaab" then ($l.c=="X_ncaab") elif $k=="std" then ($l.c=="S_std_yes") elif $k=="spread" then ($l.c=="C1_spread_no") elif $k=="anch" then ($l.c=="A_ml_yes" or $l.c=="C1_spread_yes" or $l.c=="A_ml_no") elif $k=="n98" then ($l.c=="C2_no_ceiling" and $l.a>=0.98) elif $k=="rush" then ($l.c=="C2_no_ceiling" and $l.ser=="KXNFLRSHYDS" and $l.a<0.95) elif $k=="nlt85" then ($l.c=="C2_no_ceiling" and $l.a<0.85) elif $k=="tail" then ($l.c=="C1_total_no" or $l.c=="C1_tt_no") else false end)|any);
def run($name;$r): map(select(.priced)) | map(. as $tk | ($tk.legs|map(select(veto($r)|not))) as $k | ($tk.legs|map(select(veto($r)))) as $v | {n:($k|length), m:($k|map(1-.y)|add // 0), pa:($k|map(.a)|reduce .[] as $x (1;.*$x)), vh:($v|map(.y)|add // 0), vm:($v|map(1-.y)|add // 0), d:$tk.d}) | map(select(.n>0)) | (map(select(.m==0))|length) as $c | (map(.pa)|add) as $e | {rule:$name, tickets:length, legs_kept:(map(.n)|add), vetoed_hits:(map(.vh)|add), vetoed_misses:(map(.vm)|add), clean:$c, le1:(map(select(.m<=1))|length), exp_clean:($e*100|round/100), rho:(($c/$e)*100|round/100), z:((($c-$e)/(map(.pa*(1-.pa))|add|sqrt))*100|round/100), ret_per_1:((map(select(.m==0)|1/.pa)|add // 0)/length*1000|round/1000), med_mult:(map(1/.pa)|sort|.[length/2|floor]|.*10|round/10)};
```

Walk-forward (`res_unique_wf.jsonl`): for each slate date `d`, the haircut for component `c` is the mean of `(ask − y)` over earlier-dated legs of that component if there are at least 50, else 0; `p_wf = clamp(ask − haircut, 0.5, 0.999)`. `st` is the game-clustered helper from `CLA-452_scripts/README.md`.

## Golden values

- `res_cf_rules` R0: 215 tickets, 1 clean, 6.93 expected; R8: 193 tickets, 25 clean, 19.35 expected, rho 1.29, z 1.51.
- `res_unique_wf` C1_tailno a85: 107 legs, 103 hits, ask 0.895, +6.7 pp, z 2.82.
- R1 + R2 alone (drop PROT < 96c and NCAAB) reproduces CLA-452's 19 clean tickets.
