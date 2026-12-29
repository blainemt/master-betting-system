# CLA-403 scripts

Report: `../cla-403_leg_selection_rules_follow_through_on_report_cla_364_leg_sel.md`. Worker 6, Dec 27 2026, from 9:19 PM PT. `python3` was refused, so every number comes from inline `jq`. `cla403_rules.py` is a port that was **never executed**.

No SQLite database was opened. No outcome for a game dated Dec 27 or later was read. The Dec 27 ticket rows used in Q9 are fill receipts (price, legs, quotes) with no outcomes.

## Inputs

| File | What |
|---|---|
| `../CLA-361_scripts/tickets.jsonl` | 162 graded placed tickets, Nov 30–Dec 26 (the CLA-364 panel) |
| `../CLA-295_scripts/wf_plc.jsonl` | 7,272 unique graded placed legs, Nov 8–Dec 26 (wider panel; leg rows have `kind:"leg"`) |
| `../CLA-295_scripts/tickets_dec27.jsonl` | 23 Dec 27 receipts with every leg's ask and bid |
| `../CLA-394_scripts/dec27_tick_trim.jsonl` | Same 23 tickets with tick counts |
| `pool_snapshot_2112.json` | Copy of `data/prewarm_pool/latest_pool.json`, generated 9:20 PM PT Dec 27 (Dec 28 slate, GET-only) |

## Outputs

| File | Pass | Content |
|---|---|---|
| (stdout, in report 2.1) | Q1 | CLA-364 P8 re-run: all 12 codes and both totals reproduce exactly |
| `q2_tail_subclass_tickets_panel.jsonl` | Q2 | CLA-364 panel team tails split TOT_no / TOT_yes / SPR_no / SPR_yes, by sport and half |
| `q3_rule_replay_wide.jsonl` | Q3 | v1 (CLA-364) and v2 (CLA-403) admission replay on the wide panel by period, and v2 by code |
| `q4_high_band_dabble_pool.jsonl` | Q4 | 95c+ legs by class and band (Dabble pool calibration) |
| `q5_total_no_band.jsonl` | Q5 | Total and team-total NO: 80–84c vs 85–96c, by period and sport, game clustering |
| `q6_same_game_dispersion.json` | Q6 | Same-game miss dispersion of 85–95c NO ceilings by sport |
| (stdout, report 2.3) | Q7 | Same-game legs conditional on the total NO leg's outcome |
| (stdout, report 2.2) | Q8 | Total NO by series × band and NHL line |
| `q9_dec27_fill_composition.jsonl` | Q9 | Dec 27 fill ratio vs YES-leg count, width, R at mid, ebar, value at mid per $1 |
| `pool_slim.jsonl` | Q10 | Slim Dec 28 pool rows; admission codes in report section 5 |
| `cla403_rules.py` | — | Unexecuted Python port of the v2 rules |

## Shared jq functions (wide panel)

```
def sub: (.t|split("-")[0]) as $s | if .sp=="ncaab" then "NCAAB" elif .cls=="prot_floor_yes" then "PROT_YES" elif .cls=="std_prop_yes" then "STD_YES" elif .cls=="prop_no_ceiling" then "NO_CEIL" elif ($s|test("SPREAD|WINMARGIN")) then "SPR_"+.sd elif ($s|test("TOTAL")) then "TOT_"+.sd elif ($s|test("GAME")) then "ML_"+.sd else "OTHER" end;
def r1: if .c=="NCAAB" then "B_NCAAB" elif .c=="STD_YES" then "B_STDYES" elif .c=="PROT_YES" then (if .a>=0.96 then "A_PROT96" else "B_PROT" end) elif .c=="NO_CEIL" then (if .a>=0.85 and .a<0.95 then "A_NOCEIL" else "B_NOCEIL" end) elif (.c|test("^(TOT|SPR)_")) then (if .a>=0.82 and .a<0.97 then "A_TAIL" else "B_TAIL" end) elif .c=="ML_yes" then (if .a>=0.85 then "A_ML" else "B_ML" end) else "B_OTHER" end;
def r2: if (.c|test("^SPR_")) then "B_SPREAD" elif .c=="TOT_yes" then (if .a>=0.85 and .a<0.95 then "A_TOTYES_BULK" else "B_TOTYES" end) else r1 end;
def cell: . as $g | ($g|length) as $n | (($g|map(.y-.a)|add)/$n) as $m | (($g|map(.y)|add)/$n) as $h | (($g|map(.a)|add)/$n) as $aa | ($g|group_by(.d)|map(map(.y-.a-$m)|add)) as $s | {n:$n,days:($s|length),hit:($h*1000|round/1000),ask:($aa*1000|round/1000),diff_pp:($m*1000|round/10),se_pp:(if ($s|length)>1 then (($s|map(.*.)|add)|sqrt)/$n*1000|round/10 else null end),brier:(($g|map((.y-.a)*(.y-.a))|add)/$n*10000|round/10000)};
```

Driver for Q3: `grep -v '"kind":"tab"' wf_plc.jsonl | jq -s -c '<defs> map(select(.a >= 0.80)) | map(. + {c: sub}) | map(. + {v1: r1, v2: r2, per:(if .d < "2026-12-03" then "A_nov08_dec02" elif .d <= "2026-12-14" then "B_dec03_14" else "C_dec15_26" end)}) | (group_by([.per, (.v1|startswith("A_"))]) | …), (group_by(.v2) | …)'`

Note: in r2 the A_TAIL code covers only TOT_no (spreads and total YES are dispatched first), so in the v2 output `A_TAIL` means total/team-total NO at 82–97c. The CLA-403 rule itself uses 85–97c (Q5).

Q6 (dispersion): `map(select(.cls=="prop_no_ceiling" and .sp != "ncaab" and .a >= 0.85 and .a < 0.95)) | group_by(.gk) | map({n:length, m:(map(1-.y)|add), e:(map(1-.a)|add), v:(map(.a*(1-.a))|add)}) | map(select(.n >= 4))`, ratio = Σ(m−e)² / Σv. It is centred on the ask, so a class that beats its ask shows a slightly inflated ratio.

Q10 pool admission (Dec 28 snapshot):

```
def dec: if .sp=="NCAAB" then "BLOCK_NCAAB" elif (.w == null or .w > 0.05) then "BLOCK_WIDE" elif .a >= 0.99 then "BLOCK_NEAR_CERTAIN" elif (.lt|test("spread")) then "SHADOW_SPREAD" elif .lt=="prot_yes_floor" then (if .a >= 0.96 then "ADMIT_PROT_ANCHOR" else "BLOCK_PROT_LT96" end) elif (.lt|test("total_no")) then (if .a >= 0.85 and .a < 0.97 then "ADMIT_TOTAL_NO_BOOSTER" else "BLOCK_BAND" end) elif (.lt|test("total_yes")) then (if .a >= 0.85 and .a < 0.95 then "ADMIT_TOTAL_YES_BULK" else "BLOCK_BAND" end) else "BLOCK_OTHER" end;
```

Golden values for a port test: Q3 v2 by code `A_TAIL` n 144 diff +5.9; `B_SPREAD` n 219 diff −4.4; `B_PROT` n 649 diff −6.1; `A_PROT96` n 90 hit 1.000. Q5 85–96 n 107 hit 0.963 ask 0.895. Q6 NBA disp 1.006, NHL 1.228. Q10: 6 ADMIT_TOTAL_NO_BOOSTER, 7 ADMIT_TOTAL_YES_BULK, 17 SHADOW_SPREAD, 11 BLOCK_WIDE.
