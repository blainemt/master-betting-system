# CLA-199 scripts and extracts

Written 2026-12-27 by Claude Architect Worker 7 (parallel runner). Python and DuckDB were refused in this
runner, so every computed number in the report comes from the single-line jq programs below, run from the
repo root. Paths are relative to `research/claude_architect/reports/`.

## Files

| File | Rows | What it is |
|---|---:|---|
| `um_bum_ncs.jsonl` | 88 | Public Umpire Metrics career rows (snapshot through 2026-09-27) plus `ncs_q0`, `ncs_q50`, `ncs_q75` (net called strikes per game = CALL + 2·SELL + 2q·(blown − 1.271)) and `third_g60` (BUM third among the 78 umpires with 60+ plate games; null below 60) |
| `oneday_game_decomp.jsonl` | 15 | 2025-07-04, per game: takes, `call`, `sell_close`, `routine_ball` (RB), `balls_all`, `strikes_all`, `csae`, blown calls by direction, `ident_gap` (CALL + 2·balls − CSAE, must be 0) and `proxy_gap` (what the public-table proxy misses = −2·RB) |
| `cla199_bum_asof_walkforward_proto.py` | - | UNEXECUTED prototype: as-of BUM / CALL / SELL / CSAE rebuild from pitch-level Statcast and tests B2–B5 of the report |

Inputs reused: `CLA-095_scripts/um_leaderboard.jsonl`, `CLA-095_scripts/takes_scored_logo_20250704.jsonl`,
`CLA-095_scripts/join_20250704.jsonl`, `CLA-096_scripts/out_mlb_ump.json`.

Field notes for the scored takes: `d` signed edge distance in inches (positive = true strike), `p` league
called-strike probability (leave-one-game-out fit on that day), `g` league accuracy, `gc` the same capped at
0.995, `cs` called strike, `ok` correct call.

## Programs

Shared helpers (paste in front of each program that uses them):

```
def mean: add/length; def cov(f;g): (map(f)|mean) as $mf | (map(g)|mean) as $mg | (map((f-$mf)*(g-$mg))|add)/(length-1); def sd(f): cov(f;f)|sqrt; def cor(f;g): cov(f;g)/(sd(f)*sd(g)); def r3: .*1000|round/1000;
```

**P1. Leaderboard correlations and spreads (report §4.2, first table).** `jq -s -c` on `um_leaderboard.jsonl`:

```
def stats: {n:length, sd_call:sd(.call_g), sd_sell:sd(.sell_g), sd_ncs:sd(.call_g+2*.sell_g), r_bum_call:cor(.bum_grade;.call_g), r_bum_sell:cor(.bum_grade;.sell_g), r_call_sell:cor(.call_g;.sell_g), r_bum_ncs:cor(.bum_grade;.call_g+2*.sell_g), r_sell_ncs:cor(.sell_g;.call_g+2*.sell_g), r_bum_blown:cor(.bum_grade;.blown_g), r_bum_allpct:cor(.bum_grade;.all_pct), r_bum_g:cor(.bum_grade;.g)}; {all:stats, g100:(map(select(.g>=100))|stats), g60:(map(select(.g>=60))|stats)}
```

**P2. Sensitivity to the blown-call split q (§4.2, second table).**

```
(map(.blown_g)|mean) as $mb | def ncs($q): .call_g+2*.sell_g+2*$q*(.blown_g-$mb); def blk: {q0:{r:cor(.bum_grade;ncs(0)), sd:sd(ncs(0))}, q25:{r:cor(.bum_grade;ncs(0.25)), sd:sd(ncs(0.25))}, q50:{r:cor(.bum_grade;ncs(0.5)), sd:sd(ncs(0.5))}, q75:{r:cor(.bum_grade;ncs(0.75)), sd:sd(ncs(0.75))}, q100:{r:cor(.bum_grade;ncs(1)), sd:sd(ncs(1))}, r_sell_q50:cor(.sell_g;ncs(0.5)), r_sell_q75:cor(.sell_g;ncs(0.75))}; {all:blk, g60:(map(select(.g>=60))|blk)}
```

**P3. Rank buckets of 11 (§4.2, third table).**

```
sort_by(.rk) | [range(0;88;11) as $i | .[$i:$i+11]] | map({rk:"\(.[0].rk)-\(.[-1].rk)", bum:(map(.bum_grade)|mean), games:(map(.g)|mean), lt60:(map(select(.g<60))|length), call_g:(map(.call_g)|mean), sell_g:(map(.sell_g)|mean), ncs:(map(.call_g+2*.sell_g)|mean), blown_g:(map(.blown_g)|mean), all_pct:(map(.all_pct)|mean)}) | .[]
```

**P4. Thirds with standard errors (§4.2, fourth table).** `jq -s -c` on `um_bum_ncs.jsonl`:

```
map(select(.third_g60!=null)) | group_by(.third_g60) | map({third:.[0].third_g60, n:length, bum:(map(.bum_grade)|mean), games_total:(map(.g)|add), call:(map(.call_g)|mean), sell:(map(.sell_g)|mean), blown:(map(.blown_g)|mean), ncs_q0:(map(.ncs_q0)|mean), ncs_q50:(map(.ncs_q50)|mean), ncs_q75:(map(.ncs_q75)|mean), se_ncs_q50:((map(.ncs_q50)|mean) as $m | (map((.ncs_q50-$m)*(.ncs_q50-$m))|add/(length-1)|sqrt)/(length|sqrt))}) | .[]
```

**P5. One-day decomposition and identity (§3.2, §4.3).** `jq -s -c` on `takes_scored_logo_20250704.jsonl`; output saved as `oneday_game_decomp.jsonl`:

```
group_by(.gp) | map({gp:.[0].gp, takes:length, cs:(map(.cs)|add), csae:(map(.cs-.p)|add), call:(map(.ok-.g)|add), balls_all:(map(select(.d<0)|.cs-.p)|add), strikes_all:(map(select(.d>=0)|.cs-.p)|add), sell_close:(map(select(.d<0 and .g<0.9)|.cs-.p)|add), routine_ball:((map(select(.d<0 and .g>=0.9)|.cs-.p)|add) // 0), miss:(map(1-.ok)|add), blown_b2s:(map(select(.g>=0.9 and .d<0 and .cs==1))|length), blown_s2b:(map(select(.g>=0.9 and .d>=0 and .cs==0))|length)}) | map(. + {ident_gap:(.call+2*.balls_all-.csae), proxy_gap:(.call+2*.sell_close-.csae)}) | .[]
```

**P6. Direction of blown calls (§4.2).** Same input:

```
def cnt(f): map(select(f))|length; {takes:length, miss_all:cnt(.ok==0), close_n:cnt(.g<0.9), blown_ball_to_strike:cnt(.g>=0.9 and .d<0 and .cs==1), blown_strike_to_ball:cnt(.g>=0.9 and .d>=0 and .cs==0), exp_b2s:(map(select(.g>=0.9 and .d<0)|.p)|add), exp_s2b:(map(select(.g>=0.9 and .d>=0)|1-.p)|add), excl_777250:{b2s:cnt(.g>=0.9 and .d<0 and .cs==1 and .gp!="777250"), s2b:cnt(.g>=0.9 and .d>=0 and .cs==0 and .gp!="777250")}}
```

Result: 18 against 10 (expected 11.6 against 10.4); without game 777250, 11 against 8.

**P7. Public grades against one day of local metrics and outcomes (§4.3).** `jq -s -c` on `join_20250704.jsonl`:

```
map(. + {kpa:(.out.k/.out.pa), bbpa:(.out.bb/.out.pa), spk:(.out.k_sp_home+.out.k_sp_away), ncs_pub:(.pub.call_g+2*.pub.sell_g)}) | {r_pubbum_locbum:cor(.pub.bum_grade;.loc.bum_raw), r_pubcall_loccall:cor(.pub.call_g;.loc.call), r_pubsell_locsell:cor(.pub.sell_g;.loc.sell), r_pubncs_loccsae:cor(.ncs_pub;.loc.csae), r_pubbum_loccsae:cor(.pub.bum_grade;.loc.csae), r_pubbum_kpa:cor(.pub.bum_grade;.kpa), r_pubbum_bbpa:cor(.pub.bum_grade;.bbpa), r_pubbum_spk:cor(.pub.bum_grade;.spk), r_pubbum_runs:cor(.pub.bum_grade;.runs), r_loccsae_kpa:cor(.loc.csae;.kpa), r_loccsae_bbpa:cor(.loc.csae;.bbpa), low_bum_half:(sort_by(.pub.bum_grade)|.[0:7]|{bum:(map(.pub.bum_grade)|mean),spk:(map(.spk)|mean),kpa:(map(.kpa)|mean),csae:(map(.loc.csae)|mean),runs:(map(.runs)|mean)}), high_bum_half:(sort_by(.pub.bum_grade)|.[8:15]|{bum:(map(.pub.bum_grade)|mean),spk:(map(.spk)|mean),kpa:(map(.kpa)|mean),csae:(map(.loc.csae)|mean),runs:(map(.runs)|mean)})}
```

**P8. Derived sizes (§4.1, §4.4, §4.5, §4.7, §4.8, §4.9, §5.2).** `jq -n -c`:

```
{sb:([0.618,0.591,0.551,0.529,0.621,0.651,0.576,0.600,0.538,0.514]|map(2*./(1+.))), persist:{bum:(0.726/0.761), call:(0.670/0.741), sell:(0.572/0.765), sell_h1h2:(0.514/0.621), sell_winter:(0.447/0.550), bum_winter:(0.593/0.631)}, game_r:(0.954*((30/38.5)|sqrt)*((1/9.5)|sqrt)), chain:([0.342,0.975,1.290]|map({d:., k:(.*0.21*0.30), y2:(.*0.21*0.30*6.2), y3:(.*0.21*0.30*10.8), n8:(.*0.21*0.30*9.2), n9:(.*0.21*0.30*5.9), n10:(.*0.21*0.30*3.9), runs:(.*0.135), o65:(.*0.135*2.7), o45:(.*0.135*4.8)})), seasons_y2:([0.132,0.381,0.504,0.267]|map(pow(2.5*0.59*(3|sqrt)/.;2)|round)), seasons_n9:([0.126,0.362,0.479,0.254]|map(pow(2.5*0.65*(3|sqrt)/.;2)|round)), seasons_o65:([0.125,0.355,0.47,0.249]|map(pow(2.5*1.29*(1.55|sqrt)/.;2)|round)), var:{v:(2.01*0.30*0.21*0.21), y2:(2.01*0.30*0.21*0.21/2*(0.062-0.108)*100), no9:(0-(2.01*0.30*0.21*0.21/2*(0.059-0.039)*100))}, leak:([11,23,33,60,137]|map(7.2/(.*0.81))), dollars:{combo_fair:(25/pow(0.93;6)), combo_038:(pow(0.93;5)*0.0038*25/pow(0.93;6)), dab_2legs_027:((pow(0.95;14)*pow(0.9527;2)-pow(0.95;16))*10/pow(0.95;16))}}
```

**P9. Executed walk-forward blocks (§4.4, §4.6).** `jq -c` on `CLA-096_scripts/out_mlb_ump.json`:

```
{T2:.T2_stability, T3:.T3_starter_K_rungs, T4:.["T4_kalshi_K_legs_2026_width_lt_5c_ask_ge_0.85"], T5:.T5_totals_vs_close, placebo:.placebo_shuffled_umpires_within_season}
```

## Notes for the next worker

- The identity CSAE = CALL + 2·(SELL + RB) is exact; the public table lacks RB, so any "net zone size" built
  from the leaderboard carries an unknown term tied to the direction of blown calls.
- The join file's `loc.bum_raw` used a slightly different expected-weight convention from P5's raw pieces;
  P7 uses the join file's value as stored.
- Single game 777250 (nine blown calls, seven of them balls called strikes) drives several one-day numbers;
  P6 and the report show results with and without it.
