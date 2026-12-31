# CLA-933 scripts and outputs

Pass 4 walk-forward of MLB-03 (barrel % and pull-air % vs park and wind). Run 2026-12-30, about 5:40–6:05 AM PT, as single-line `jq` programs (Python was not available in the runner; `jq -f` is refused there, so programs are pasted inline). Input: `../CLA-631_scripts/j631.jsonl` (6,476 games, 2023-03-30 to 2025-08-16). No SQLite, no network, no paid compute.

`cla933_asof_features.py` is a prototype and has **not been executed**.

## Files

| File | Pass | Content |
|---|---|---|
| `f933.jsonl` | 1 | per game: `res`, `pn`, `car`, `cs`, `wo_p`, `wc_p`, `T_p`, `ext`, `day`, `cb` (ceiling busts k 6..9), `fm` (floor misses k 5..7), plus the j631 fields used |
| `g933.jsonl` | 11a | `f933` plus `sn`, `sv` (as-of venue-season drift) |
| `res_p2_carry_ols.json` | 2 | OLS of `res` on series carry; market reaction; day/night |
| `res_p3_carry_tails.json` | 3 | tail tables by carry class (plug-in z) |
| `res_p4_tilts.json` | 4 | one-parameter logit tilts, 2024 → 2025 and reverse: `cs`, yesterday's wind `wp`, today's wind `wt` |
| `res_p5_asof_wind.json` | 5 | tail tables under yesterday's and today's wind flags; flag persistence |
| `res_p6_extras.json` | 6 | extras rate by close band and wind class; bust split; calibration by band |
| `res_p7_venue_noise.json` | 7 | park dispersion Q (plug-in variance), cross-season correlations |
| `res_p8_three_season_raw.json` | 8 | model-free cold/hot series cells in each of three seasons |
| `res_p9_venue_wf_heat.json` | 9 | park tercile rule 2024 → 2025, per-season Q and cells, heat as-of |
| `res_p10_model_variance_z.json` | 10 | all key cells again with the model-variance z; Q with model variance |
| `res_p11_venue_season_drift.json` | 11b | drift slope, class tables, tilts |
| `res_p12_drift_robustness.json` | 12 | three-season band-matched check, roof split, no-Colorado, dose, veto impact |
| `res_p13_drift_clusters.json` | 13 | venue-season clustered errors, leave-one-park-out, half-season split |

## Pass 1: feature table

```
jq -s -c 'map(. + {dn: (.d | strptime("%Y-%m-%d") | mktime / 86400 | floor), res: (.tot - .tl)}) | sort_by(.dn, .t) | (reduce .[] as $g ({}; .[$g.vn] += [{dn: $g.dn, res: $g.res, wo: $g.wo, wc: $g.wc, T: $g.T}])) as $byv | .[] | . as $g | [ $byv[$g.vn][] | select(.dn < $g.dn and .dn >= ($g.dn - 4)) ] as $pv | ($pv | length) as $pn | ($pv | map(.res) | add // 0) as $sr | ([ $pv[] | select(.dn >= ($g.dn - 1)) ] | last) as $yd | (.t[11:13] | tonumber) as $h | {pk, y, d, dn, vn, home, roof, T, ws, wo, wc, w_cf, w_lat, tl, tp, mv, tot, res, r5, inn, ext: (if (.inn // 9) > 9 then 1 else 0 end), day: (if $h >= 15 and $h <= 21 then 1 else 0 end), pn: $pn, car: (if $pn > 0 then ($sr / $pn) else null end), cs: ($sr / ($pn + 2)), wo_p: ($yd.wo // null), wc_p: ($yd.wc // null), T_p: ($yd.T // null), pc, pf, cb: ([6,7,8,9] | map(if $g.tot > (($g.tl + .) | floor) then 1 else 0 end)), fm: ([5,6,7] | map(if $g.tot <= (($g.tl - .) | floor) then 1 else 0 end))}' ../CLA-631_scripts/j631.jsonl > f933.jsonl
```

Checks printed after the build: 6,476 rows; wind classes calm_cross 2,018, in10 294, in_lt10 896, out10 707, out_lt10 1,384, roof 1,177; `pn` 0..4 = 1,063 / 1,127 / 1,139 / 1,648 / 1,499; `cs` SD 1.50; 568 extras games; close+8 bust 5.30% against 5.23% predicted and close−6 miss 4.74% against 5.44% on the 4,117 games with baseline probabilities.

## Pass 11a: as-of venue-season drift

State is reset each season and updated only after a whole date has been emitted, so same-day games never see each other.

```
jq -s -c 'sort_by(.dn, .t) | group_by(.dn) | reduce .[] as $day ({y: 0, L: {s: 0, n: 0}, V: {}, out: []}; (if $day[0].y != .y then {y: $day[0].y, L: {s: 0, n: 0}, V: {}, out: .out} else . end) | . as $st | (if $st.L.n >= 50 then ($st.L.s / $st.L.n) else 0.4 end) as $lm | .out += [ $day[] | . as $g | ($st.V[$g.home] // {s: 0, n: 0}) as $v | $g + {sn: $v.n, sv: (($v.s - $v.n * $lm) / ($v.n + 20))} ] | reduce $day[] as $g (.; .L.s += $g.res | .L.n += 1 | .V[$g.home].s += $g.res | .V[$g.home].n += 1)) | .out[]' f933.jsonl > g933.jsonl
```

## Shared definitions used by the analysis passes

```
# residuals per game (2024-2025 rows, where pc and pf exist)
ec  = sum_k (cb_k - pc_k)                      # ceilings, k = 6..9
ef  = sum_k (fm_k - pf_k)                      # floors,   k = 5..7
efc = ef - 3 * (season mean of ef / 3)         # season-centred floors
# model variance of the number of busted nested rungs
vc  = pc[0] + 3*pc[1] + 5*pc[2] + 7*pc[3] - (sum pc)^2
vf  = pf[0] + 3*pf[1] + 5*pf[2] - (sum pf)^2
z_model   = sum(ec) / sqrt(sum(vc))            # new in this pass
z_plug_in = sum(ec) / sqrt(sum over dates of (date sum of ec)^2)   # earlier passes

# OLS with clustered errors (cluster key .d = date, or .k = home + season)
def ols: (map(.x)|add/length) as $mx | (map(.y)|add/length) as $my | (map((.x-$mx)*(.x-$mx))|add) as $sxx | ((map((.x-$mx)*(.y-$my))|add)/$sxx) as $b | ($my - $b*$mx) as $a | ((group_by(.d) | map(map((.x-$mx)*(.y-$a-$b*.x))|add) | map(.*.)|add|sqrt) / $sxx) as $se | {n:length, b:$b, se:$se, t:($b/$se)};

# one-parameter logit tilt: Newton fit on the training season, Brier change on the test season
def fit: . as $L | reduce range(0;20) as $i (0; . as $g | ($L | map((1/(1+((0-(.l + $g*.x))|exp))) as $q | [(.x*(.y-$q)), (.x*.x*$q*(1-$q))]) | [(map(.[0])|add), (map(.[1])|add)]) as $gh | $g + ($gh[0]/$gh[1]));
def score($g): map((1/(1+((0-(.l + $g*.x))|exp))) as $q | {d, db: ((.y-$q)*(.y-$q) - (.y-.p)*(.y-.p))}) | {n: length, dB: (map(.db)|add/length), se: ((group_by(.d)|map(map(.db)|add)|map(.*.)|add|sqrt)/length)};
```

Classes: series carry hot `cs >= 1.5`, cold `cs <= -1.5`, none `pn == 0`; drift hot `sv >= 0.5`, cold `sv <= -0.5`, early `sn < 10`; park terciles on the 2024 per-leg gap (9 / 10 / 9 of 28 parks, ATH and TB dropped). Close bands: `<= 7`, `7.5-8`, `8.5-9`, `>= 9.5`.

## Traps met

- The plug-in clustered z overstates deficits on skewed tail legs (few busts make the cell's own variance tiny). Park dispersion Q read 54.6 with it and 35.9 with the model variance. Use `z_model`.
- `j631.jsonl` has no away club. Park and home-club effects cannot be separated from it.
- Venue names change between seasons (Minute Maid Park to Daikin Park, Guaranteed Rate Field to Rate Field), so season-long features key on the home club code and four-day features key on the venue name.
- Most earlier MLB extracts and all raw MLB sources were archived on Dec 29-30 (see report section 12 and `research/backup_bot/manifests/`).
