# CLA-286 summary programs (as run, Dec 27, 2026, about 13:30–13:45 PT)

Every program below was run inline as a single-quoted, one-line `jq` call in this session. The input path is relative to `research/claude_architect/reports/CLA-286_scripts/`. "Headline output" is the result as printed, trimmed to the main fields.

Two versions of the clustered-SE helper `st` appear:
- **A (placed legs)** has no small-sample factor (CR0) and labels the price field `ask`. Its SEs are about 3% below CLA-196's, because CLA-196 used CR1. The n values and gaps match CLA-196 exactly.
- **B to D (tracked legs)** apply CR1, `sqrt(G/(G-1))`, and label it `price`.

The Python `gap_summary` ports version B; `cr1=False` gives version A's SE.

## A. NEW_CATEGORY parity with CLA-196 and the Dec 26 forward day

Input: `s2_wf_placed.jsonl` (`jq -s -c`).

```jq
def st($k): if length==0 then {n:0} else (length) as $n | (map(.y - .a)|add/$n) as $m | {n:$n, nd:([.[].d]|unique|length), ng:([.[].g]|unique|length), hit:((map(.y)|add/$n*10000|round)/100), ask:((map(.a)|add/$n*10000|round)/100), gap_pp:(($m*10000|round)/100), se_pp:(((group_by(.[$k])|map((map(.y - .a - $m)|add)|.*.)|add|sqrt)/$n*10000|round)/100)} end; (map(select(.di>=10 and .d<="2026-12-25"))) as $T | (map(select(.d=="2026-12-26"))) as $F | (map(select(.di>=10))) as $W | {parity_thin_all:($T|map(select(.n_prior<30))|st("d")), parity_thin_exprot:($T|map(select(.NEW_CATEGORY))|st("d")), parity_rest_exprot:($T|map(select(.n_prior>=30 and .c5!="PROT_YES"))|st("d")), parity_thin_90_exprot:($T|map(select(.NEW_CATEGORY and .a>=0.9))|st("d")), parity_rest_90_exprot:($T|map(select(.n_prior>=30 and .c5!="PROT_YES" and .a>=0.9))|st("d")), fwd26_flag:($F|map(select(.NEW_CATEGORY))|st("g")), fwd26_rest:($F|map(select(.NEW_CATEGORY|not) | select(.c5!="PROT_YES"))|st("g")), fwd26_flag_cells:($F|map(select(.NEW_CATEGORY))|group_by(.cs)|map({cs:.[0].cs,n:length,hits:(map(.y)|add),np:.[0].n_prior})), wf_all_flag:($W|map(select(.NEW_CATEGORY))|st("d")), wf_all_rest:($W|map(select(.NEW_CATEGORY|not) | select(.c5!="PROT_YES"))|st("d")), wf_flag_90:($W|map(select(.NEW_CATEGORY and .a>=0.9))|st("d")), wf_rest_90:($W|map(select((.NEW_CATEGORY|not) and .c5!="PROT_YES" and .a>=0.9))|st("d"))}
```

Headline output:

| Set | n | Gap (pp) | SE (pp) | Note |
|---|---:|---:|---:|---|
| `parity_thin_all` | 880 | −4.31 | 1.46 | CLA-196: 880, −4.31 (1.50) |
| `parity_thin_exprot` | 548 | −2.22 | 1.21 | CLA-196: 548, −2.22 (1.25) |
| `parity_rest_exprot` | 5,744 | +0.17 | 0.46 | |
| `parity_thin_90_exprot` | 232 | −1.30 | 1.74 | |
| `parity_rest_90_exprot` | 2,280 | −0.05 | 0.50 | |
| `fwd26_flag` | 3 | | | 2 hits; cells `ncaaf\|LINE_no` and `nfl\|LINE_no` |
| `fwd26_rest` | 180 | +0.16 | 2.38 | game-clustered |
| `wf_all_flag` (through Dec 26) | 551 | −2.34 | 1.22 | |
| `wf_all_rest` | 5,924 | +0.17 | 0.45 | |
| `wf_flag_90` | 234 | −1.22 | 1.72 | |
| `wf_rest_90` | 2,348 | +0.11 | 0.52 | |

## B. CLV parity (Dec 3–25) and the Dec 26 forward day

Input: `s4_trk_flags.jsonl` (`jq -s -c`).

```jq
def st($p;$k): if length==0 then {n:0} else (length) as $n | (map(.y - .[$p])|add/$n) as $m | (group_by(.[$k])|length) as $G | {n:$n, nd:([.[].d]|unique|length), ng:([.[].g]|unique|length), hit:((map(.y)|add/$n*10000|round)/100), price:((map(.[$p])|add/$n*10000|round)/100), gap_pp:(($m*10000|round)/100), se_pp:(((group_by(.[$k])|map((map(.y - .[$p] - $m)|add)|.*.)|add|sqrt)/$n*(if $G>1 then ($G/($G-1)|sqrt) else 1 end)*10000|round)/100)} end; (map(select(.d<="2026-12-25"))) as $A | (map(select(.d=="2026-12-26"))) as $B | {clv_parity:($A|group_by(.clv_b)|map({b:.[0].clv_b, s:st("fa";"d"), vs_close:st("lm";"d")})), clv_parity_hi:($A|map(select(.fm>=0.9))|group_by(.clv_b)|map({b:.[0].clv_b, s:st("fa";"d")})), clv26:($B|group_by(.clv_b)|map({b:.[0].clv_b, s:st("fa";"g"), vs_close:st("lm";"g"), mean_clv:(map(.clv_c)|add/length*100|round/100)})), clv26_hi:($B|map(select(.fm>=0.9))|group_by(.clv_b)|map({b:.[0].clv_b, s:st("fa";"g"), mean_clv:(map(.clv_c)|add/length*100|round/100)})), clv_ratio_dec3_25:($A|map(select(.CLV_NEG))|{gap:(map(.y-.fa)|add/length), clv:(map(.clv_c)|add/length/100)}|.r=(.gap/.clv)), clv_ratio26:($B|map(select(.CLV_NEG))|{n:length, gap:(map(.y-.fa)|add/length), clv:(map(.clv_c)|add/length/100)}|.r=(.gap/.clv))}
```

Headline output, Dec 3–25:

| Bucket | n | Hit | Gap vs first ask (pp) | Gap vs close (pp) |
|---|---:|---:|---:|---:|
| `neg` | 10,495 | 82.51% | −2.75 (SE 0.31) | +0.71 |
| `flat` | 13,862 | | −0.44 | +0.06 |
| `pos` | 1,355 | | +5.48 | +1.78 |

- CLA-196 reported `neg` 10,062 legs, 82.32% hit, −2.75. The bucket edge differs because this stage rounds `clv_c` to 0.01c and so counts exact −2c moves as `neg`.
- Ratio of the gap to mean CLV in the `neg` bucket: 0.795 (CLA-196: 0.78).

Headline output, Dec 26:

| Bucket | n | Hit | Gap vs first ask (pp) | Gap vs close (pp) | Mean CLV |
|---|---:|---:|---:|---:|---:|
| `neg` | 468 | 84.4% | −2.21 (SE 1.98) | +2.64 | −4.85c |
| `flat` | 733 | | +0.18 | | |
| `pos` | 64 | | +4.52 | | |

Dec 26 ratio: 0.456. First mid 90c+ on Dec 26: `neg` 139 legs, −1.57 pp.

## C. MODEL_GAP_WARN against the ask

Input: `s4_trk_flags.jsonl`. The program is version B's `st`, applied to `map(select(.tight and .la >= 0.8 and .c1 != null))`:

```jq
def st($p;$k): if length==0 then {n:0} else (length) as $n | (map(.y - .[$p])|add/$n) as $m | (group_by(.[$k])|length) as $G | {n:$n, nd:([.[].d]|unique|length), ng:([.[].g]|unique|length), hit:((map(.y)|add/$n*10000|round)/100), price:((map(.[$p])|add/$n*10000|round)/100), gap_pp:(($m*10000|round)/100), se_pp:(((group_by(.[$k])|map((map(.y - .[$p] - $m)|add)|.*.)|add|sqrt)/$n*(if $G>1 then ($G/($G-1)|sqrt) else 1 end)*10000|round)/100)} end; map(select(.tight and .la >= 0.8 and .c1 != null)) as $T | ($T|map(select(.d<="2026-12-25"))) as $A | ($T|map(select(.d=="2026-12-26"))) as $B | {a_warn2:($A|map(select(.MODEL_GAP_WARN))|st("la";"d")), a_nowarn:($A|map(select(.MODEL_GAP_WARN|not))|st("la";"d")), a_warn5:($A|map(select(.MODEL_GAP_WARN5))|st("la";"d")), a90_warn2:($A|map(select(.MODEL_GAP_WARN and .la>=0.9))|st("la";"d")), a90_nowarn:($A|map(select((.MODEL_GAP_WARN|not) and .la>=0.9))|st("la";"d")), a90_warn5:($A|map(select(.MODEL_GAP_WARN5 and .la>=0.9))|st("la";"d")), b_warn2:($B|map(select(.MODEL_GAP_WARN))|st("la";"g")), b_nowarn:($B|map(select(.MODEL_GAP_WARN|not))|st("la";"g")), b_warn5:($B|map(select(.MODEL_GAP_WARN5))|st("la";"g")), b90_warn2:($B|map(select(.MODEL_GAP_WARN and .la>=0.9))|st("la";"g")), b90_nowarn:($B|map(select((.MODEL_GAP_WARN|not) and .la>=0.9))|st("la";"g")), a_warn2_sp:($A|map(select(.MODEL_GAP_WARN))|group_by(.sp)|map({sp:.[0].sp, s:st("la";"d")})), b_warn2_sp:($B|map(select(.MODEL_GAP_WARN))|group_by(.sp)|map({sp:.[0].sp, s:st("la";"g")}))}
```

Headline output, Dec 3–25 (gap against the ask):

| Set | n | Gap (pp) | SE (pp) |
|---|---:|---:|---:|
| `a_warn2` | 1,841 | −0.50 | 0.75 |
| `a_nowarn` | 16,027 | −1.02 | 0.32 |
| `a_warn5` | 829 | −2.83 | 1.08 |
| `a90_warn2` | 732 | 0.00 | 0.85 |
| `a90_nowarn` | 8,835 | −1.07 | 0.22 |
| `a90_warn5` | 253 | −0.79 | 2.01 |

- By sport for `warn2`: NCAAB 1,684 legs at −1.01; NHL 157 legs at +4.94.
- Dec 26: `b_warn2` is 3 NHL legs, 2 hits; `b_warn5` has 0 legs; `b_nowarn` is 831 legs at +0.05.

## D. MODEL_GAP_WARN against the mid, and the CLV float threshold

Input: `s4_trk_flags.jsonl`. The `st` definition is the same as in B and C. The tail of the program is:

```jq
map(select(.tight and .la >= 0.8 and .c1 != null and .d<="2026-12-25")) as $A | {m_warn2:($A|map(select(.MODEL_GAP_WARN))|st("lm";"d")), m_nowarn:($A|map(select(.MODEL_GAP_WARN|not))|st("lm";"d")), m_warn5:($A|map(select(.MODEL_GAP_WARN5))|st("lm";"d")), m90_warn2:($A|map(select(.MODEL_GAP_WARN and .la>=0.9))|st("lm";"d")), m90_nowarn:($A|map(select((.MODEL_GAP_WARN|not) and .la>=0.9))|st("lm";"d")), m90_warn5:($A|map(select(.MODEL_GAP_WARN5 and .la>=0.9))|st("lm";"d")), half1_warn5:($A|map(select(.MODEL_GAP_WARN5 and .d<="2026-12-13"))|st("lm";"d")), half2_warn5:($A|map(select(.MODEL_GAP_WARN5 and .d>"2026-12-13"))|st("lm";"d")), warn5_sp:($A|map(select(.MODEL_GAP_WARN5))|group_by(.sp)|map({sp:.[0].sp,s:st("lm";"d")})), raw_float_neg:(map(select(.d<="2026-12-25" and (.lm - .fa) <= -0.02))|length), raw_float_pos:(map(select(.d<="2026-12-25" and (.lm - .fa) >= 0.02))|length)}
```

Headline output (gap against the mid):

| Set | n | Gap (pp) | SE (pp) |
|---|---:|---:|---:|
| `m_warn2` | 1,841 | +0.52 | 0.77 |
| `m_nowarn` | 16,027 | −0.01 | 0.31 |
| `m_warn5` | 829 | −1.83 | 1.10 |
| `m90_warn2` | 732 | +1.13 | 0.86 |
| `m90_nowarn` | 8,835 | +0.01 | 0.20 |
| `m90_warn5` | 253 | +0.29 | 2.01 |
| `half1_warn5` | 484 | −2.42 | 1.27 |
| `half2_warn5` | 345 | −1.01 | 2.13 |

- Every `warn5` leg is NCAAB.
- Float CLV buckets: 10,230 `neg` and 1,312 `pos`. A strict `< -0.02` test also gives 10,230. Neither reproduces CLA-196's 10,062, so the difference in bucket counts is unexplained.

## E. Top 16, one leg per game, by mid, by model, and by mid without MODEL_GAP_WARN legs

Input: `s4_trk_flags.jsonl`.

```jq
map(select(.tight and .c1 != null)) | group_by(.d) | map(select(([.[].g]|unique|length) >= 16)) | map(. as $day | {d:.[0].d, games:([.[].g]|unique|length), by:(["lm","c1","lm_nowarn"] | map(. as $key | ($day | map(select($key != "lm_nowarn" or (.MODEL_GAP_WARN|not))) | map(.score=(if $key=="c1" then .c1 else .lm end)) | group_by(.g) | map(sort_by(-.score, -.la, .tk)|first) | sort_by(-.score, -.la, .tk) | .[0:16]) as $s | {k:$key, n:($s|length), hits:($s|map(.y)|add), perfect:(($s|map(.y)|add)==16)}))}) | {slates:length, summary:(map(.by)|transpose|map({k:.[0].k, slates:length, legs:(map(.n)|add), hits:(map(.hits)|add), perfect:(map(select(.perfect))|length)})), d26:(map(select(.d=="2026-12-26")))}
```

Headline output: 19 slates.

| Ranking | Hits | Perfect slates |
|---|---:|---:|
| By mid | 296 of 304 | 11 |
| By model `c1` | 292 of 304 | 9 |
| By mid, dropping MODEL_GAP_WARN legs | 296 of 304 | 11 (no warn leg is ever in the mid top 16) |

On Dec 26 every ranking got 15 of 16.

## F. Ticket replay summary (pre-bet audit consumer)

Input: `s5_ticket_replay.jsonl`. This is the null-guarded version; the first attempt failed on an empty subset.

```jq
def g: {tickets:length, stake:((map(.stake_usd)|add // 0)*100|round/100), won:(map(select(.won))|length), exp_wins_ask:((map(.p_all_ask)|add // 0)*100|round/100), legs:(map(.n_legs)|add), misses:(map(.misses)|add), exp_misses:((map(.exp_misses_ask)|add // 0)*10|round/10)}; {all:g, with_newcat:(map(select(.n_new_cat>0))|g), no_newcat:(map(select(.n_new_cat==0))|g), with_prot_sub96:(map(select(.n_prot_sub96>0))|g), no_flags:(map(select(.n_prot_sub96==0 and .n_new_cat==0))|g), flagged_legs:([.[].legs[]|select(.NEW_CATEGORY)]|{n:length, hits:(map(.y)|add), ask_sum:(map(.ask)|add*100|round/100)}), newcat_by_cs:([.[].legs[]|select(.NEW_CATEGORY)]|group_by(.cs)|map({cs:.[0].cs,n:length,hits:(map(.y)|add)})), dec26:(map(select(.slate=="2026-12-26"))|g), dec26_newcat:(map(select(.slate=="2026-12-26" and .n_new_cat>0))|g), stake_null:(map(select(.stake_usd==null))|length)}
```

Headline output:

| Set | Tickets | Staked | Won | Expected wins at ask | Misses | Expected misses |
|---|---:|---:|---:|---:|---:|---:|
| All | 339 | $584.39 | 6 | 13.75 | 1,687 | 1,590.2 |
| With a NEW_CATEGORY leg | 120 | $198.95 | 2 | 4.69 | | |
| Without | 219 | $385.44 | 4 | 9.06 | | |
| With a `*PROT` YES leg under 96c | 54 | $94.48 | 0 | 1.82 | 331 | 275.6 |
| No flags | 177 | $309.71 | 4 | 7.38 | | |
| Dec 26 | 23 | $115.92 | 0 | 0.69 | | |

- NEW_CATEGORY legs inside tickets (all dates, including the warm-up dates): 979 hits of 1,237 against an ask sum of 997.16.
- No Dec 26 ticket carried a NEW_CATEGORY leg.

## G. Forward-seed profile (Dec 27, ungraded)

Input: `shadow_legs_2026-12-27.jsonl`. The profile ran before the field rename; `yes_prop_noprot` counted the old field, which is now `NEEDS_PROT_TWIN`.

```jq
{n:length, sp:(group_by(.sport)|map({k:.[0].sport,n:length})), c5:(group_by(.class5)|map({k:.[0].class5,n:length})), tight:(map(select(.tight_quote))|length), newcat:(map(select(.NEW_CATEGORY))|length), newcat_cells:(map(select(.NEW_CATEGORY))|group_by(.cell)|map({k:.[0].cell,n:length,np:.[0].cell_prior_n})), warn2:(map(select(.MODEL_GAP_WARN))|length), warn5:(map(select(.MODEL_GAP_WARN5))|length), prot_sub96:(map(select(.PROT_FLOOR_OK==false))|length), prot_ok:(map(select(.PROT_FLOOR_OK==true))|length), yes_prop_noprot:(map(select(.NEEDS_PROT_TWIN))|length), excl:(map(select(.LIVE_EXCLUDED_SPORT))|length), tight90:(map(select(.tight_quote and .mid>=0.9))|{n:length, exp_hits:(map(.mid)|add*10|round/10)})}
```

Headline output:

| Field | Value |
|---|---|
| Legs | 1,310 (NBA 1,201, NHL 109) |
| Class | NO_PROP 861, YES_PROP 449 |
| Tight quotes | 1,308 |
| NEW_CATEGORY | 0 |
| MODEL_GAP_WARN | 2 |
| MODEL_GAP_WARN5 | 0 |
| `*PROT` legs (either floor result) | 0 |
| Needing a `*PROT` twin | 449 |
| Excluded sport | 0 |
| Tight at 90c+ | 296, with 274.1 expected hits at the mid |
