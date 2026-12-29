# CLA-551 scripts (Cross-Sport Transfer: "5. Status at 5:23 PM PT")

Run from `/workspace/master-betting` on Dec 28, 2026, 01:57–02:15 PT. Every number in the report comes from the inline `jq` passes below. `python3` was not used: in this runner it needs approval. `status_tier_shadow.py` is an **unexecuted** port of P1 plus the shadow flags.

No SQLite database was opened. The only inputs are earlier extracts: `CLA-295_scripts/wf_plc.jsonl` (7,272 unique placed Kalshi legs, games Nov 8–Dec 26) and `CLA-055_scripts/legs_graded.jsonl` (Dabble). No Dec 27+ result was read.

| File | Pass | Content |
|---|---|---|
| `rows551.jsonl` | P1 | One row per placed leg, with these as-of counts from strictly earlier dates: `n_own`/`r_own` (same sport, series, side and band), `n_ser` (same sport, series and side, any band), `n_xs`/`r_xs` (other sports, same generic series, side and band) |
| `res_p2_tiers.json` | P2 | Hit against ask by status tier, pooled and by sport (80–99¢, and all asks) |
| `res_p3_within.json` | P3 | Within date×sport demeaned residuals by tier, both halves, Dec-only raw, tier composition |
| `res_p4_controls.json` | P4 | Within date×sport×class, ex-NCAAB, raw by class, borrowed cross-sport status, sign of the established tier's prior |
| `res_p5_noceiling.json` | P5 | Within-class FE by class, NO-ceiling raw by sport and halves, series-level tier |
| `res_p6_wf.json` | P6 | Walk-forward tier offset (shrink K=200), applied to the ask: ΔBrier vs the ask, game-clustered z, Dec 1–26 |
| `res_p7_dabble.json` | P7 | Dabble graded legs: novelty tier by league, stat and side against devigged q |
| `res_p8_window.json` | P8 | Placement-weighted misses, Dec 26 window by tier and class, 85¢+ cut, U0 share by sport |

## Conventions
- Bands: lo < 0.80 ≤ 80 < 0.85 ≤ 85 < 0.90 ≤ 90 < 0.96 ≤ 96. Main analysis uses ask 0.80–0.99.
- Tiers: U0 has `n_own` = 0, T1_29 has 1–29, E30 has 30 or more.
- Game-clustered z = mean(r) / (sqrt(Σ_g R_g²)/n).
- Generic series = the ticker prefix with `KX(NCAAMB|NCAAF|NBA|NHL|NFL)` replaced by `G`, so KXNBATOTAL and KXNHLTOTAL both map to GTOTAL.

## Programs (single line each, paste inline)

P1 (writes rows551.jsonl):
```
jq -c 'select(.kind=="leg" and .a != null)' research/claude_architect/reports/CLA-295_scripts/wf_plc.jsonl | jq -s -c 'def bd: if .a < 0.80 then "lo" elif .a < 0.85 then "80" elif .a < 0.90 then "85" elif .a < 0.96 then "90" else "96" end; map(. + {ser:(.t|split("-")[0]), bd:bd} | . + {gen:(.ser|sub("^KX(NCAAMB|NCAAF|NBA|NHL|NFL)";"G")), k:"\(.sp)|\(.ser)|\(.sd)|\(.bd)", ks:"\(.sp)|\(.ser)|\(.sd)"} | . + {kg:"\(.gen)|\(.sd)|\(.bd)"}) as $L | ($L|group_by(.k)|map(. as $g | map(. as $x | ($g|map(select(.d < $x.d))) as $P | {t:$x.t, n_own:($P|length), r_own:($P|map(.y - .a)|add // 0)}))|add|map({key:.t, value:.})|from_entries) as $O | ($L|group_by(.ks)|map(. as $g | map(. as $x | {t:$x.t, n_ser:($g|map(select(.d < $x.d))|length)}))|add|map({key:.t, value:.n_ser})|from_entries) as $S | ($L|group_by(.kg)|map(. as $g | map(. as $x | ($g|map(select(.d < $x.d and .sp != $x.sp))) as $P | {t:$x.t, n_xs:($P|length), r_xs:($P|map(.y - .a)|add // 0)}))|add|map({key:.t, value:.})|from_entries) as $X | $L | map(. as $x | {t, sp, cls, ser, gen, sd, bd, a, y, d, gk, copies, n_own:$O[$x.t].n_own, r_own:$O[$x.t].r_own, n_ser:$S[$x.t], n_xs:$X[$x.t].n_xs, r_xs:$X[$x.t].r_xs}) | .[]' > research/claude_architect/reports/CLA-551_scripts/rows551.jsonl
```

Shared cell definition (P2–P5, P8). The residual `.e` is `y − a` for raw cells, or the residual demeaned within the named fixed-effect group:
```
def tier: if .n_own == 0 then "U0" elif .n_own < 30 then "T1_29" else "E30" end; def cell: (length) as $n | (map(.e)) as $r | (group_by(.gk)|map(map(.e)|add)) as $G | {n:$n, G:($G|length), D:(map(.d)|unique|length), d_pp:(($r|add/$n)*1000|round/10), z:(if ($G|map(.*.)|add) > 0 then (($r|add/$n)/(($G|map(.*.)|add|sqrt)/$n)*100|round/100) else null end)};
```
Fixed effects: P3 demeans `r` within `group_by(.d + .sp)`, and P4/P5 within `group_by(.d + .sp + .cls)`, then take the tier cells of the demeaned `e`.

P6 (walk-forward tier offset). For each date d from Dec 1 on, the offset is Σ(y−a)/(n+200) over legs of the same tier (or tier+class) on dates before d. It is added to the ask and clipped to [0.5, 0.995]. Then e = (y−p)² − (y−a)², with game-clustered z. The full body is the P6 command in the session log. Its structure is `[ $D[] as $d | ($H|map(select(.d < $d))) as $P | … offsets … | $H[] | select(.d == $d) | … ]`.

P7 (Dabble): key is league|stat|side, with the as-of `n_own` taken from earlier dates. Cell residual is hit − q.

## Golden values (80–99¢ placed legs)
- Raw: U0 n 895, hit 0.858 against ask 0.893, −3.4 pp, z −2.29. T1_29 n 2,366, −1.5 pp, z −1.78. E30 n 2,770, +0.7 pp, z 1.15.
- Within date×sport: U0 −1.9 (z −1.41). Within date×sport×class: U0 −0.8 (z −0.64).
- P6 walk-forward: tier-only ΔBrier −0.61e-4 (z −0.36). Tier×class −1.25e-4 (z −0.78). n 4,427.
