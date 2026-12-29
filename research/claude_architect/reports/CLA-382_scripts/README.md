# CLA-382 scripts: leg-selection rules from niche models and reverse-engineered sharp accounts

Research only. No database, network, production file, bet, RFQ, daemon or git action. Every number in the CLA-382 report comes from the single-line `jq` programs below, run inline from the repo root on 2026-12-27 between 20:50 and 21:30 PT. `python3` was refused in this runner ("requires approval"), so `cla382_leg_rules.py` was written against these programs and has **not been executed**.

No result from a game on or after Dec 27, 2026 was read. The Dec 27 file used for the worked examples (`CLA-286_scripts/shadow_legs_2026-12-27.jsonl`) holds pre-game quotes only; its `result` field is null on every row.

## Inputs (all written by earlier briefs)

| File | Rows | What it is |
|---|---:|---|
| `../CLA-286_scripts/s4_trk_flags.jsonl` | 26,977 | Tracked Kalshi legs Dec 3–26: first and last pre-game ask and mid (`fa`, `fm`, `la`, `lm`), production `cal_p` at first and last quote (`c0`, `c1`), result `y`, sport `sp`, side `sd`, ticker `tk`, `tight` (width at most 5c) |
| `../CLA-286_scripts/s2_wf_placed.jsonl` | 8,021 | Placed ticket legs Sep–Dec 26 with ask `a`, result `y`, sport-and-class cell `cs`, as-of placed count `n_prior`, `NEW_CATEGORY` |
| `../CLA-286_scripts/s5_ticket_replay.jsonl` | 339 | Graded tickets with per-leg cell flags, expected misses at the ask and P(all legs) at the ask |
| `../CLA-286_scripts/shadow_legs_2026-12-27.jsonl` | 1,310 | Ungraded Dec 27 candidate legs (quotes 14:08–17:05 UTC) |

Live-eligible universe in every pass: `sp` is `nba` or `nhl` (the tracked panel has no NFL, NCAAF or MLB legs; NCAAB is live-excluded), `tight`, last ask at least 0.85 and below 1.

Shared helpers (prefix of every program):

```
def cse(f): length as $N | (map(f)|add/$N) as $m | (group_by(.d)|map(map(f - $m)|add)) as $S | ($S|length) as $G | (if $G>1 then ((($S|map(.*.)|add) * $G/($G-1))|sqrt)/$N else null end); def r3: .*1000|round/1000; def pp: if .==null then null else .*100|.*100|round/100 end;
```

`cse` is the slate-date-clustered standard error of a mean, with the G/(G−1) small-sample factor.

## P1: mid, ask and cal_p calibration by fold (report section 3.1)

```
jq -s -c '<helpers> map(select((.sp=="nba" or .sp=="nhl") and .tight and .la!=null and .la>=0.85 and .la<1 and .y!=null and .lm!=null)) | map(. + {f:(if .d<="2026-12-12" then "F1" elif .d<="2026-12-19" then "F2" else "F3" end)}) | (group_by(.f) + [.]) | map({f:(if (map(.f)|unique|length)>1 then "ALL" else .[0].f end), n:length, dates:(map(.d)|unique|length), nba:(map(select(.sp=="nba"))|length), hit:(map(.y)|add/length|r3), ask:(map(.la)|add/length|r3), mid:(map(.lm)|add/length|r3), hm_pp:((map(.y-.lm)|add/length)*100|.*100|round/100), hm_se:(cse(.y-.lm)*100|.*100|round/100), b_mid:(map(pow(.lm-.y;2))|add/length|.*100000|round/100000), b_ask:(map(pow(.la-.y;2))|add/length|.*100000|round/100000), nc:(map(select(.c1!=null))|length), b_cal:(map(select(.c1!=null)|pow(.c1-.y;2))|add/length|.*100000|round/100000)})' ../CLA-286_scripts/s4_trk_flags.jsonl
```

Check values: ALL n 7,634, 19 dates, hit 0.901, ask 0.908, mid 0.899, hit − mid +0.25 (SE 0.34), Brier mid 0.08763, ask 0.08767, cal_p 0.08760.

## P2: ask band by leg class (section 3.2)

Same filter; `bd` bands 85–89, 90–93, 94–95, 96–97, 98–99c; `cl` = NO, PROT_YES (ticker contains PROT), STD_YES. `kap` = mean ln(ask) / ln(hit rate).

Note: the program as first run labelled the pooled-band groups with the class of their first row. In the report those five rows are the pooled bands (`all_cl` = 2), not the NO class. No PROT ticker occurs in the live-eligible tracked panel at 85c+.

## P3: production model gap (EV) buckets by half (section 3.3)

```
jq -s -c '<helpers> map(select((.sp=="nba" or .sp=="nhl") and .tight and .la!=null and .la>=0.85 and .la<1 and .y!=null and .lm!=null and .c1!=null)) | map(. + {h:(if .d<="2026-12-19" then "H1" else "H2" end), gb:((.c1 - .la) as $g | if $g <= -0.05 then "g1_le_m5" elif $g < -0.02 then "g2_m5_m2" elif $g < 0.02 then "g3_flat" elif $g < 0.05 then "g4_p2_p5" else "g5_ge_p5" end)}) | [group_by(.gb)[], (group_by(.h)[]|group_by(.gb)[])] | map({h:(if (map(.h)|unique|length)>1 then "ALL" else .[0].h end), gb:.[0].gb, n:length, dates:(map(.d)|unique|length), hit:(map(.y)|add/length|r3), ask:(map(.la)|add/length|r3), mid:(map(.lm)|add/length|r3), cal:(map(.c1)|add/length|r3), hm:(map(.y-.lm)|add/length|pp), se:(cse(.y-.lm)|pp), ha:(map(.y-.la)|add/length|pp)})' ../CLA-286_scripts/s4_trk_flags.jsonl
```

The first run failed with "null and number cannot be multiplied" because `cse` returns null for a one-date group; the `pp` guard above fixes it.

## P5: first-to-last mid move (CLV) buckets (section 3.4)

```
jq -s -c '<helpers> map(select((.sp=="nba" or .sp=="nhl") and .tight and .la!=null and .la>=0.85 and .la<1 and .y!=null and .lm!=null and .fa!=null and .fm!=null)) | map(. + {h:(if .d<="2026-12-19" then "H1" else "H2" end), mv:((.lm - .fm)*100|round)}) | map(. + {mb:(if .mv <= -3 then "m1_drop3" elif .mv < 0 then "m2_drop" elif .mv == 0 then "m3_flat" elif .mv < 3 then "m4_rise" else "m5_rise3" end), w:((.la-.lm)*200|round)}) | [(group_by(.h)[]|group_by(.mb)[]), (map(select(.mb=="m3_flat"))|group_by(.sd)[]), (map(select(.mb=="m3_flat"))|group_by(.w)[])] | map({h:(map(.h)|unique|join(",")), mb:(map(.mb)|unique|join(",")), sd:(map(.sd)|unique|join(",")), w:(map(.w)|unique|join(",")), n:length, dates:(map(.d)|unique|length), hit:(map(.y)|add/length|r3), last_mid:(map(.lm)|add/length|r3), h_last:(map(.y-.lm)|add/length|pp), se_last:(cse(.y-.lm)|pp)})' ../CLA-286_scripts/s4_trk_flags.jsonl
```

The pooled version (entry-ask view, `h_entry` = y − fa) is the same program without the `h` split and with `h_entry:(map(.y-.fa)|add/length|pp), se_entry:(cse(.y-.fa)|pp)` added.

## P6: category auto-block, walk-forward on placed legs (section 3.5)

```
jq -s -c '<helpers> map(select(.sp!="ncaab" and .sp!="cbb" and .y!=null and .a!=null)) as $A | ($A|map(.d)|unique) as $D | [ $D[] as $dd | ($A|map(select(.d < $dd))|group_by(.cs)|map({key:.[0].cs, value:{n:length, g:(map(.y-.a)|add/length)}})|from_entries) as $P | $A[] | select(.d==$dd) | . + {pn:($P[.cs].n // 0), pg:($P[.cs].g)} ] | map(select(.pn>=30 and .a>=0.85)) | map(. + {blk:(if .pg <= -0.03 then "BLOCK_le_m3" elif .pg < 0 then "neg_0_3" elif .pg < 0.03 then "pos_0_3" else "pos_ge3" end)}) | group_by(.blk) | map({blk:.[0].blk, n:length, dates:(map(.d)|unique|length), cells:(map(.cs)|unique), hit:(map(.y)|add/length|r3), ask:(map(.a)|add/length|r3), prior_gap:(map(.pg)|add/length|pp), gap:(map(.y-.a)|add/length|pp), se:(cse(.y-.a)|pp)})' ../CLA-286_scripts/s2_wf_placed.jsonl
```

A cell's record on date D uses only placed legs dated strictly before D.

## P7: NEW_CATEGORY on placed legs, NCAAB excluded (section 3.6)

```
jq -s -c '<helpers> map(select(.sp!="ncaab" and .sp!="cbb" and .y!=null and .a!=null)) | [ (group_by(.NEW_CATEGORY)[]), (map(select(.a>=0.85))|group_by(.NEW_CATEGORY)[]), (map(select(.NEW_CATEGORY))|group_by(.cs)[]) ] | map({nc:(map(.NEW_CATEGORY)|unique), a85:(map(.a>=0.85)|unique), cs:(map(.cs)|unique|if length>3 then length else . end), n:length, dates:(map(.d)|unique|length), hit:(map(.y)|add/length|r3), ask:(map(.a)|add/length|r3), gap:(map(.y-.a)|add/length|pp), se:(cse(.y-.a)|pp)})' ../CLA-286_scripts/s2_wf_placed.jsonl
```

## P8: kappa buckets (section 3.7)

```
jq -s -c '<helpers> map(select((.sp=="nba" or .sp=="nhl") and .tight and .la!=null and .la>=0.85 and .la<=0.97 and .y!=null and .lm!=null and .lm<1)) | map(. + {kap:((.la|log)/(.lm|log)), h:(if .d<="2026-12-19" then "H1" else "H2" end)}) | map(. + {kb:(if .kap>=0.95 then "k1_ge95" elif .kap>=0.90 then "k2_90_95" elif .kap>=0.85 then "k3_85_90" else "k4_lt85" end)}) | [group_by(.kb)[], (group_by(.h)[]|group_by(.kb)[])] | map({h:(map(.h)|unique|join(",")), kb:.[0].kb, n:length, dates:(map(.d)|unique|length), hit:(map(.y)|add/length|r3), ask:(map(.la)|add/length|r3), mid:(map(.lm)|add/length|r3), hm:(map(.y-.lm)|add/length|pp), se:(cse(.y-.lm)|pp), brier_mid:(map(pow(.lm-.y;2))|add/length*100000|round/100000)})' ../CLA-286_scripts/s4_trk_flags.jsonl
```

## P9: tickets by sub-96c *PROT and NEW_CATEGORY content (section 3.8)

```
jq -s -c 'map(select(.won!=null)) | map(. + {k:((if .n_prot_sub96>0 then "prot_sub96" else "no_sub96" end) + "|" + (if .n_new_cat>0 then "newcat" else "no_newcat" end))}) | group_by(.k) | map({k:.[0].k, tickets:length, won:(map(select(.won))|length), exp_won:(map(.p_all_ask)|add*100|round/100), stake:(map(.stake_usd)|add*100|round/100), legs_mean:(map(.n_legs)|add/length*10|round/10), misses_mean:(map(.misses)|add/length*100|round/100), exp_miss:(map(.exp_misses_ask)|add/length*100|round/100)})' ../CLA-286_scripts/s5_ticket_replay.jsonl
```

## W1–W3: worked ladders from the Dec 27 candidate pool (section 6)

W3 (mid ranking against kappa ranking, one leg per player, no game cap):

```
jq -s -c 'map(select((.LIVE_EXCLUDED_SPORT|not) and .class5=="NO_PROP" and .tight_quote and .mid!=null and .mid>=0.85 and .ask<=0.97 and .width_c<=5)) | group_by(.player) | map(sort_by(-.mid, .width_c)|.[0]) | map(. + {kap:((.ask|log)/(.mid|log))}) as $P | ["mid","kappa"] | map(. as $rk | ($P | if $rk=="mid" then sort_by(-.mid, .width_c) else sort_by(-.kap, -.mid) end) as $L | {rank:$rk, rungs:([100,250,500,1000] | map(. as $M | ([foreach $L[] as $x ({la:0, lm:0, k:0}; .la += ($x.ask|log) | .lm += ($x.mid|log) | .k += 1; .)] | map(select((0 - .la) >= ($M|log))) | first) as $h | if $h == null then {M:$M, legs:null} else ($L[0:$h.k]) as $T | {M:$M, legs:$h.k, mult:((0 - $h.la)|exp|round), p_win:($h.lm|exp*100000|round/100000), R:(($h.lm - $h.la)|exp*1000|round/1000), exp_miss:($T|map(1-.mid)|add*100|round/100), mean_ask:($T|map(.ask)|add/length*1000|round/1000), games:($T|map(.game_id)|unique|length), max_game_share:($T|group_by(.game_id)|map(length)|max / $h.k *100|round), nhl:($T|map(select(.sport=="nhl"))|length)} end))})' ../CLA-286_scripts/shadow_legs_2026-12-27.jsonl
```

W1 is the same pool with a hard cap of four legs per game applied greedily in mid order (`reduce … if (.g[$l.game_id] // 0) >= 4 then . else …`): 76 legs, maximum multiplier 98x at the ask, so no rung is reachable. W1b applies caps of 3, 4 and 6 per game greedily in κ order (`sort_by(-.kap, -.mid) | reduce .[] as $l ({g:{}, out:[]}; if ((.g[$l.game_id] // 0) >= $cap) then . else … end)`): maximum multipliers 516, 2,578 and 39,795; 100x in 42, 45 and 46 legs. W2 compares one and two legs per player.

## Python port

`cla382_leg_rules.py` implements the rule engine of report section 5 (admission, vetoes, exposure caps, kappa-ranked ladder fill, Dabble 16-leg picker, shadow rows). Written against the programs above; **not executed** (Python refused). Its `_selftest()` reproduces the W3 kappa-ranked 100x row when pointed at the Dec 27 seed; run it when Python is allowed:

```
python3 -I /workspace/master-betting/research/claude_architect/reports/CLA-382_scripts/cla382_leg_rules.py ladder \
  --pool /workspace/master-betting/research/claude_architect/reports/CLA-286_scripts/shadow_legs_2026-12-27.jsonl --rungs 100,250,500,1000
```
