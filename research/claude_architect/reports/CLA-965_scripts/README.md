# CLA-965 scripts: BUM walk-forward validation, pass 4

Run 2026-12-30, about 7:28 to 7:50 AM PT, Claude Architect worker 3. Tools: inline `jq` only (`python3 -c` needed approval). Report: `../cla-965_walk_forward_validation_1_bum_baseball_umpire_metric_r_saber.md`.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-965_scripts`, `L` = `R/CLA-663_scripts/l663.jsonl` (input, read only). Absolute paths, no `cd`. Chain calls with `&&`, not `;`. Write negative literals as `(0-1)`.

## Files

| File | What |
|---|---|
| `s965.jsonl` | 4,423 starter-starts: `d, m, gp, pid, hp, z, bz, sz, acc, bum, q, ter, ncl, nr, hits, EK, R, Rhi, Rlo, Rmid, V, VN, W`. Check: `{n:length, sumR:(map(.R)|add)}` = 4423, 75.11 (same as `CLA-936_scripts/s936.jsonl`) |
| `res_p1_p4_start_level.json` | Ladder-sum slopes, dispersion, pooled coupling, width, interaction |
| `res_p3b_coupling_halves.json` | Coupling by third × half, by month, game-sum variance |
| `res_p5_wf_mid_offset.json` | Monthly expanding mid-offset walk-forward, arms `A_bz` and `B_lo` × 6 classes |
| `res_p6_bucket_tables.json` | Class × third cells, extremes, slopes, third-versus-rest |
| `res_p7_same_game_pairs.json` | Leg-level pair covariances (date-clustered t is degenerate when a cell has no double miss) |
| `res_p8_pair_counts_replay.json` | Exact pair 2×2 counts; slate replays |
| `res_p9_coupling_placebo.json` | Umpire-clustered SE, 1,000 random-label reassignments, leave-one-umpire-out |

## Conventions

- `bz` = (shrunk BUM − 0.38545)/11.7413, prior-only (2023–2025). `ter` from the prior table: low `bz ≤ −0.4149`, high `bz ≥ 0.3741`; `UQ` unqualified, `NA` no umpire row. `q` = qualified.
- **`sz` is not SELL.** It equals the called-strike rating `z` (slope 1.0011, t 496).
- Classes: F90 `ap >= 0.90`; F96 `ap >= 0.96`; N90 `(1-bp) >= 0.90` with `p = 1-mp`, `h = 1-y`; N95; RT `mp <= 0.25`; ALL.
- SEs cluster by date `d` unless stated. Halves split at 2026-07-01. Test months 2026-05 to 2026-09.
- Shared helpers `r4`, `r6`, `ols(x; y)`, `cm(f)`, `sd(f)` are the ones in `R/CLA-936_scripts/README.md` (here `ols` has the guard `if length<3 then null else … end`).

## Extract

`jq -s -c '…' L > S/s965.jsonl`:
```
group_by("\(.gp)_\(.pid)") | map((map(.mp)) as $P | {d:.[0].d, m:.[0].m, gp:.[0].gp, pid:.[0].pid, hp:.[0].hp, z:.[0].z, bz:.[0].bz, sz:.[0].sz, acc:.[0].acc, bum:.[0].bum, q:.[0].q, ter:.[0].ter, ncl:.[0].ncl, nr:length, hits:(map(.y)|add), EK:(map(.mp)|add), R:(map(.y-.mp)|add), Rhi:((map(select(.mp<=0.25)|(.y-.mp))|add) // 0), Rlo:((map(select(.mp>=0.75)|(.y-.mp))|add) // 0), Rmid:((map(select(.mp>0.25 and .mp<0.75)|(.y-.mp))|add) // 0), V:(map(.mp*(1-.mp))|add), VN:([$P[] as $a | $P[] as $b | ((if $a<$b then $a else $b end) - $a*$b)]|add), W:(map(.wp)|add/length)}) | sort_by(.d) | .[]
```
`VN` is the exact variance of `R` when rung outcomes are nested: cov(yᵢ, yⱼ) = min(pᵢ, pⱼ) − pᵢpⱼ.

## Passes

**P1–P4** (`jq -s -c '<helpers> …' S/s965.jsonl`). Core definitions; the output keys in `res_p1_p4_start_level.json` name each regression:
```
. as $A | ($A|map(select(.q==true) | . + {lo:(if .ter=="low" then 1 else 0 end), abz:(.bz|fabs), E:(.R*.R - .VN), D:(.Rhi-.Rlo)})) as $Q | ($A|map(.R)|add/length) as $mu | …
P1: $Q|ols(.bz;.R), halves, ols(.sz;.R), ols(.acc*100;.R), ols(.bz;.Rlo|.Rhi|.Rmid|.EK), $A|group_by(.ter)|cm(.R), cells bz<=(0-1), bz>=1, bz<=(0-1.5), by month
P2: ratio = Σ R² / Σ VN by ter; $Q|ols(.bz;.E), ols(.abz;.E), ols(.lo;.E) and halves, ols(.bz;.D), ols(.bz;.W)
P3: $A|group_by(.gp)|map(select(length==2))|map({d:.[0].d, ter:.[0].ter, bz:.[0].bz, e:((.[0].R-$mu)*(.[1].R-$mu))}) | cm(.e) all and by ter; ols(.bz;.e)
P4: $Q|map(select(.z!=null))|group_by(.ter)|ols(.z;.R); ols(.z*(0-.bz);.R); ols(.z;.bz); ols(.z;.sz)
```
This pass took a little over two minutes.

**P3b** (`S/s965.jsonl`): the P3 game rows plus `m`, `q`, then `cm(.e)` by third × half, `ols(.bz;.e)` by half, and the low-versus-high contrast as `map(select(.ter=="low" or .ter=="high") | . + {x:(if .ter=="low" then 1 else 0 end)})|ols(.x;.e)` overall, by half and by month. Game-sum variance: `map((.s-.es)|.*.)|add/length` with `s` = both starters' hits, `es` = both `EK`.

**P5** (`jq -s -c '…' L`, background, about two minutes): the `lg`, `sg`, `clip`, `fit`, `prep` and `wf` definitions are those of CLA-936 P2 (ridge 1 on both coefficients, 12 Newton steps, mid as offset), with two additions to the `wf` summary:
```
q0:(map(.q0)|add/length|r4), folds_won_vs_q0:(group_by(.mo)|map(((map((.h-.q0)|.*.)|add) - (map((.h-.q1)|.*.)|add)) > 0)|map(select(.))|length)
```
and the call
```
def lo: if .ter=="low" then 1 else 0 end; map(select(.q==true)) as $Z | {A_bz:{F90:($Z|prep(.ap>=0.90; .mp; .y; .bz)|wf), F96:…, N90:($Z|prep((1-.bp)>=0.90; 1-.mp; 1-.y; .bz)|wf), N95:…, RT:($Z|prep(.mp<=0.25; .mp; .y; .bz)|wf), ALL:…}, B_lo:{… same with lo in place of .bz …}}
```
Do not name a jq function `logit` (the runner refuses the substring `git`).

**P6** (`jq -s -c '<r4, guarded ols> …' L`):
```
def cmr: if length==0 then null else length as $n | (map(.h)|add/$n) as $hit | (map(.p)|add/$n) as $p | (group_by(.d)|map(map(.h-.p)|add|.*.)|add|sqrt/$n) as $se | {n:$n, st:(map(.k)|unique|length), hit:($hit|r4), p:($p|r4), ask:(map(.a)|add/$n|r4), res:(($hit-$p)|r4), se:($se|r4), brier:(map((.h-.p)|.*.)|add/$n|r4), brier_exp:(map(.p*(1-.p))|add/$n|r4)} end;
def prep(sel; pf; hf; af): map(select(sel) | {d, m, k:"\(.gp)_\(.pid)", p:(pf), h:(hf), a:(af), bz, ter, q});
def dif(sel): (map(select(.q==true)) | map(. + {x:(if sel then 1 else 0 end), e:(.h-.p)})) | ols(.x; .e);
def cells: {all:cmr, ter:(group_by(.ter)|map({t:.[0].ter} + cmr)), lo1:(map(select(.q==true and .bz<=(0-1)))|cmr), hi1:(map(select(.q==true and .bz>=1))|cmr), lo_H1:…, lo_H2:…, hi_H1:…, hi_H2:…, slope_bz:(map(select(.q==true))|ols(.bz; .h-.p)), slope_bz_H1:…, slope_bz_H2:…, lo_vs_rest:dif(.ter=="low"), hi_vs_rest:dif(.ter=="high"), lo1_vs_rest:dif(.bz<=(0-1))};
{F90:(prep(.ap>=0.90; .mp; .y; .ap)|cells), F96:…, F9096:…, F8590:…, N90:(prep((1-.bp)>=0.90; 1-.mp; 1-.y; 1-.bp)|cells), N95:…, RT:(prep(.mp<=0.25; .mp; .y; .ap)|cells), ALL:(prep(true; .mp; .y; .ap)|cells)}
```

**P7 and P8 pairs** (`jq -s -c '…' L`): one leg per starter, both starters required.
```
def pairs(sel; pick; pf; hf): group_by(.gp) | map((group_by(.pid) | map(map(select(sel)) | select(length>0) | pick)) | select(length==2) | {d:.[0].d, ter:.[0].ter, p1:(.[0]|pf), p2:(.[1]|pf), h1:(.[0]|hf), h2:(.[1]|hf)});
def tt: {n:length, both_hit:(map(select(.h1==1 and .h2==1))|length), one_miss:(map(select(.h1+.h2==1))|length), both_miss:(map(select(.h1==0 and .h2==0))|length), exp_bm_mid:(map((1-.p1)*(1-.p2))|add|r4), miss_rate:((map(2-.h1-.h2)|add)/(2*length)|r4), exp_bm_own:(((map(2-.h1-.h2)|add)/(2*length)) as $m | (length*$m*$m)|r4)};
N90:  pairs((1-.bp)>=0.90; min_by(.r); 1-.mp; 1-.y)      top: pairs(true; min_by(.mp); 1-.mp; 1-.y)
F90:  pairs(.ap>=0.90; min_by(.r); .mp; .y)             F80: pairs(.ap>=0.80; min_by(.r); .mp; .y)
safest: pairs(true; max_by(.mp); .mp; .y)               mid: pairs(true; min_by((.mp-0.5)|fabs); .mp; .y)
```
P7 adds `j = h1*h2`, `pp = p1*p2`, `e = (h1-p1)*(h2-p2)` and reports `cmp` (mean of `e`, date-clustered) by third and half.

**P8 replay**: the `rep($k; bkey; pre; key)` function is CLA-936 P7 unchanged. Pools:
```
$F = per start, lowest rung with ap>=0.90: {d, k, ap, mp, y, ter, b0:(.bz // 0)}
$D = per start, max_by(.mp)
K4_veto_low:  $F|rep(4; [0-.ap,.k]; map(select(.ter!="low")); [0-.ap,.k])      K4_veto_high: … .ter!="high"
K4_high_first: $F|rep(4; [0-.ap,.k]; .; [0-.b0,0-.ap,.k])                      K4_low_first: … [.b0,0-.ap,.k]
K8_veto_low, K8_veto_high: same with 8      D16_veto_low, D16_veto_high: $D|rep(16; [0-.mp,.k]; …; [0-.mp,.k])
```
Veto replays keep only dates where the vetoed pool still has `k` legs.

**P9 placebo** (`jq -s -c '…' S/s965.jsonl`, seconds):
```
def key($hp; $s): ((($hp % 9973) * ($s*37+11) * 7919) + $s*104729) % 1000003;
def con($lo; $hi): (($lo|map(.s)|add)/($lo|map(.n)|add)) - (($hi|map(.s)|add)/($hi|map(.n)|add));
… game rows as in P3, qualified thirds only … | group_by(.hp)|map({hp:.[0].hp, ter:.[0].ter, n:length, s:(map(.e)|add)}) as $U
obs = con(low umpires; high umpires)
umpire-clustered SE = sqrt( Σ_low (s − n·m_low)² / N_low² + Σ_high (s − n·m_high)² / N_high² )
placebo: [range(0;1000)] | map(. as $s | ($U|sort_by(key(.hp;$s))) as $P | con($P[0:28]; $P[53:80]))
leave-one-out: drop each low (then each high) umpire and recompute con
```
`key` is a deterministic pseudo-random ordering (jq has no random source); the placebo mean is −0.002 and its SD 0.191 against the analytic 0.210.

## Traps

- Pair cells with zero double misses print a large negative t from a degenerate clustered SE (high-third NO pair: t −5.4 on 0 of 503). Use the exact counts in `res_p8_pair_counts_replay.json`.
- BUM is an umpire-level label. Cluster by umpire or use the random-label placebo for any contrast between thirds; date clustering happened to agree here (0.207 against 0.210).
- A veto replay always lowers hit rate when the replacement leg has a lower mid. Run the mirror veto as a placebo before reading anything into it.
- `date` showed 15 minutes elapsed when the work felt like 35. Check the clock before cutting analysis short.
