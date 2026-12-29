# CLA-151 helper files

Everything in the CLA-151 report was computed with inline `jq`. `python3` and `duckdb` are refused in this runner, so no parquet file was read and no database was opened. Paths below are relative to `research/claude_architect/reports/`.

## Files

| File | Rows | Content |
|---|---|---|
| `g3.jsonl` | 3,224 | One row per game, 2024-25 to 2026-12-22: `g`, `s` (season start year), `d`, `H`, `A`, `sh`/`sa` (home/away shots on goal, goalie-charged), `tot` (final goals), `ot` |
| `neutral.jsonl` | 5 | Neutral-site games of 2026-27 (`nid`, venue) |
| `wf_state.jsonl` | 3,224 | `g3` rows plus `eH`/`eA`: the home and away team's prior sums by season (`hn`, `ht`, `hf`, `ha`, `rn`, `rt`, `rf`, `ra`), games on earlier dates only; `neu` flag |
| `wf_feat.jsonl` | 3,224 | As-of arena log effects `e0H`/`e0A` (raw), `e82H`/`e82A`, `e200H`/`e200A`; baseline shot predictions `ph`/`pa`; `nH`, `nA` |
| `arena_table_asof_2026-12-22.json` | 32 | Current pooled factor per rink (raw, K=82, K=200) |
| `sides.jsonl` | 600 | Game id to `{player id: "h"/"a"}` for 2026-27 |
| `sk.jsonl` | 12,861 | Skater-games: production SOG pmf `sp`, mean `sm`, outcome `s`, `side`, `H`, `A`, `neu`, arena terms (`v0`, `v82`, `v200` own-rate form; `eH82`, `eA82`, `eH200`, `eA200`, `eH0`, `eA0`) |
| `gsmb.jsonl` | 595 | 2026-27 non-neutral games: both-team SOG `S`, misses `M`, blocks `B` |
| `dab.jsonl` | 149 | Dabble SOG legs with `eH`, `eA` (K=82), home team, `hit`, model `pf` |
| `cla151_arena_sog_shadow.py` | — | Prototype with `--selftest`. **Never executed.** |

## Build programs

Each is one line with no apostrophes; paste inside single quotes.

**1. `g3.jsonl`** from `CLA-110_scripts/tg.jsonl` (`jq -s -c`):

```
group_by(.gid) | map(select(length==2)) | map((map(select(.hr=="H"))[0]) as $h | (map(select(.hr=="R"))[0]) as $r | select($h != null and $r != null) | {g: $h.gid, s: $h.s, d: $h.d, H: $h.t, A: $r.t, sh: $r.sa, sa: $h.sa, tot: $h.tot, ot: $h.ot}) | sort_by(.d, .g) | .[]
```

A team row's `sa` is shots against that team, so the home team's shots are the road row's `sa`.

**2. `wf_state.jsonl`** (`cat neutral.jsonl g3.jsonl | jq -n -c`):

```
[inputs] as $all | ($all | map(select(.nid) | .nid)) as $N | ($all | map(select(.g))) as $G | foreach $G[] as $x ({st: {}}; ($x.s|tostring) as $s | (any($N[]; . == $x.g)) as $neu | .out = ($x + {eH: (.st[$x.H] // {}), eA: (.st[$x.A] // {}), neu: $neu}) | if $neu then . else (.st[$x.H][$s] |= ((. // {hn:0,ht:0,hf:0,ha:0,rn:0,rt:0,rf:0,ra:0}) | .hn += 1 | .ht += ($x.sh + $x.sa) | .hf += $x.sh | .ha += $x.sa)) | (.st[$x.A][$s] |= ((. // {hn:0,ht:0,hf:0,ha:0,rn:0,rt:0,rf:0,ra:0}) | .rn += 1 | .rt += ($x.sh + $x.sa) | .rf += $x.sa | .ra += $x.sh)) end; .out)
```

A team plays at most once per date, so reading state before the update means only earlier dates feed a game.

**3. `wf_feat.jsonl`** (`jq -c` on `wf_state.jsonl`):

```
def pooled($st): ($st | to_entries | map(.value)) as $v | {hn: ($v|map(.hn)|add // 0), ht: ($v|map(.ht)|add // 0), rn: ($v|map(.rn)|add // 0), rt: ($v|map(.rt)|add // 0)}; def efac($st; $K): pooled($st) as $p | if ($p.hn < 5 or $p.rn < 5) then 0 else ((($p.ht/$p.hn)/($p.rt/$p.rn))|log) as $r | (2*$p.hn*$p.rn/($p.hn+$p.rn)) as $n | $r * $n/($n+$K) end; def rate($st; $s): ($st | to_entries | map((if .key == ($s|tostring) then 1 else 0.35 end) as $w | {f: ($w * (.value.hf + .value.rf)), a: ($w * (.value.ha + .value.ra)), n: ($w * (.value.hn + .value.rn))})) as $v | {f: ((($v|map(.f)|add // 0) + 277)/(($v|map(.n)|add // 0) + 10)), a: ((($v|map(.a)|add // 0) + 277)/(($v|map(.n)|add // 0) + 10))}; rate(.eH; .s) as $rH | rate(.eA; .s) as $rA | {g,s,d,H,A,sh,sa,tot,ot,neu, e0H: efac(.eH;0), e0A: efac(.eA;0), e82H: efac(.eH;82), e82A: efac(.eA;82), e200H: efac(.eH;200), e200A: efac(.eA;200), nH: pooled(.eH).hn, nA: pooled(.eA).hn, ph: (1.0164*$rH.f*$rA.a/27.7), pa: (0.9836*$rA.f*$rH.a/27.7)}
```

**4. `sk.jsonl`**: `cat wf_feat.jsonl sides.jsonl ../CLA-068_scripts/joined.jsonl | jq -n -c 'reduce inputs as $x (...)'`, branching on `.ph` (feature row), `.gid` (sides row) or neither (prediction row). Own-rate form: home skater `0.5*e_H`, road skater `e_H - 0.5*e_A`.

**5. `dab.jsonl`**: `cat ../CLA-112_scripts/ev_games.jsonl wf_feat.jsonl ../CLA-088_scripts/legs_u.jsonl | jq -n -c`. ESPN event id gives home and away (codes mapped `LA`→`LAK`, `NJ`→`NJD`, `SJ`→`SJS`, `TB`→`TBL`, `UTAH`→`UTA`); fallback is team plus slip date. 142 of 149 legs match.

## Methods

- **Slope test (team level).** `y = ln(actual / predicted)`, `v` the arena adjustment; OLS slope with intercept; date-clustered SE `sqrt(sum_d (sum_{i in d} (v_i - vbar) * resid_i)^2) / Sxx`.
- **Slope test (skater level).** One-step Poisson: `c = sum(s)/sum(sm)`, `vbar` weighted by `sm`, `b = sum((v - vbar)(s - c*sm)) / sum(c*sm*(v - vbar)^2)`, date-clustered.
- **Tilt.** `p1(x) = p(x) * exp(v*x) / Z` on the production pmf; rung probability `P(X >= k) = 1 - sum_{x<k} p(x)`.
- **Leg classes.** Floor: YES k+ with production `P(k+) >= 0.90`. Ceiling: NO k+ with `P(k+) <= 0.10`. Bands refer to the probability of the leg as bet.
- **Paired Brier change.** Mean of `(p1 - y)^2 - (p0 - y)^2`; SE `sqrt(G/(G-1) * sum_d (sum_{i in d} (x_i - mean))^2) / n` with `G` dates.
- **High-minus-low gap.** Difference of bucket hit rates; cluster score per date (or per home rink) `sum_high (h - m_high)/n_high - sum_low (h - m_low)/n_low`; SE `sqrt(G/(G-1) * sum scores^2)`.
- **Buckets.** Skater legs and team games: low `v <= -0.008`, high `v >= 0.008`. Tail totals: `e82H` at ±0.01. Dabble: `e_H` at ±0.005, favourable/unfavourable at `|v| >= 0.004`. Kalshi points: `e_H` at ±0.008, matchup form at ±0.006.

## Traps met

- The home/visitor split of the adjustment depends on the baseline. With an opponent shots-against term the adjustment is `0.5*(e_H - e_A)` for both sides; `0.5*e_H` / `e_H - 0.5*e_A` is right only for an own-rate model. The first pass mixed them and got a slope of 0.36 instead of 0.65.
- Within one season the SOG arena effect and the on-goal-share arena effect correlate 0.71 mechanically (the same shot count is in both). Use a prior-season effect to predict the current-season share (correlation −0.01).
- Prior-season game logs have no venue field, so neutral-site games cannot be removed before 2026-27.
- Goalie-charged shots differ from play-by-play skater totals by a shot in some games.
