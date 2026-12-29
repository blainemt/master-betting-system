# CLA-444 scripts: CSW % failure-mode and post-mortem review

Run on 2026-12-27 (about 22:28 to 23:00 PT) from the repo root. `python3` needed approval and was not used. Every number in the report comes from a single-line inline `jq` program; the program bodies are below. No SQLite database was opened, and no `-wal`/`-shm` file was touched. Nothing here reads results for games dated 2026-12-27 or later (MLB has no games in that window).

`R` = `research/claude_architect/reports`. All inputs were written by earlier briefs:

| Input | Written by | Content |
|---|---|---|
| `R/CLA-350_scripts/legs350.jsonl` | CLA-350 | 28,034 real 2026 Kalshi strikeout quotes (pre-game bid/ask/mid, result), joined to strictly-prior CSW features; also realized K, batters faced, same-start CSW |
| `R/CLA-350_scripts/shadow_mlb01_rules_2026_replay_v2.jsonl` | CLA-350 | rule-stage verdicts; 1,182 `pick` rows with `rank` |
| `R/CLA-255_scripts/asof.jsonl` | CLA-255 | 17,839 starter rows for 2023 to 2026 with strictly-prior features |
| `R/CLA-352_scripts/g352.jsonl` | CLA-352 | 6,352 MLB games for 2023 to 2025 (closing total `tl`, closing over probability `tp`, final total, M0 tail probabilities `pc`/`pf`) |
| `data/real_kalshi_combos.jsonl`, `research/loss_autopsy/counterfactuals_all.jsonl` | production ledgers (read only) | settled placed tickets; the only MLB ticket is dated 2026-09-23 |

## Outputs

| File | Rows | Program |
|---|---|---|
| `res_a_veto_counterfactuals.jsonl` | 14 | pass A |
| `g444.jsonl` | 4,663 games (2023: 1,600; 2024: 1,765; 2025: 1,298) with both starters in `asof.jsonl` | pass T0 |
| `shadow_cla444_postmortem_2026.jsonl` | 3,359 | pass S (schema `cla444.mlb01.csw_postmortem.leg.v1`) |

Results of passes B to R were printed and copied into the report. They were not saved separately; re-run each body to reproduce them.

## Frozen constants (all from 2023 to 2025 starters, so fixed before any 2026 quote)

- Tercile cuts from `asof.jsonl`, seasons 2023 to 2025 (13,272 rows): `csw_s` 0.273721 / 0.289983; `sw_s` 0.107911 / 0.125550; `cs_s` 0.156709 / 0.170223; `bf_exp` 21.899624 / 23.285714; `csw_trend` -0.003768 / 0.002444.
- Strikeout rate on CSW, OLS on the same rows: `k_hat = -0.269345 + 1.739631 * csw_s` (r = 0.798). `k_gap = k_s - k_hat`; tercile cuts -0.012079 / 0.010761.
- Combined-starter CSW (`c2` = mean of the two starters' `csw_s`) cuts from 2024 games: 0.276864 / 0.287503.

## Programs (paste as a single-quoted inline program)

**Cut pass.** `jq -s -c '<body>' R/CLA-255_scripts/asof.jsonl`
`map(select(.season<=2025)) | def q($a;$p): ($a|sort) as $s | $s[(($s|length)*$p|floor)]; {n:length, csw:[q(map(.csw_s);0.333),q(map(.csw_s);0.667)], sw:[...], cs:[...], bf:[...], ks:[...], tr:[...]}`

**Pass M (miss taxonomy, two-sided).** `jq -s -c '<body>' R/CLA-350_scripts/legs350.jsonl`
`map(select(.m and .ask>=0.85 and .ask<1)) | map(. + {short:(.apa != null and .apa <= .bf - 6), col:(.acsw != null and .acsw <= .csw - 0.05)}) | map(. + {tag:(if .short then "SHORT_OUTING" elif .col then "CSW_COLLAPSE" else "NORMAL_LENGTH_NORMAL_CSW" end)}) | ... group_by(.tag) with share of misses, share of hits, miss rate; misses grouped by (.r - .ak)`

**Pass A (veto counterfactuals).** Same input. Rules V1 to V13 as in report section 4. For each: vetoed-set n, hit, mid, excess (hit minus mid), date-clustered z = sum(y - mid) / sqrt(sum over dates of (sum within date)^2), split H1 (Mar to Jun) and H2 (Jul to Sep), kept set, misses and winners removed. Output `res_a_veto_counterfactuals.jsonl`.

**Pass B (collapse by tier and V12 within rung).** Same input; tier by `csw` cuts; `p_col`, `p_short`, miss rate; V12 excess by rung. The first version had a precedence bug (`length/(length)` returned 1); the corrected program wraps `(map(select(.col))|length)/$n`.

**Pass K (ticket replay).** `jq -s -c '<body>' R/CLA-350_scripts/shadow_mlb01_rules_2026_replay_v2.jsonl`
Picks grouped by slate; for k in 3, 4, 6, take the first k by sort key among the eligible picks, for slates with at least k; ticket y = min of leg results; `prod_mid` = product of `booked_p`; `roi_at_ask` = mean of y / product of `yes_ask` - 1 (no fees, no RFQ haircut). Variants BASE (rank), NO_SEPT, TILT_V12 (sort key `[not v12, rank]`), VETO_V9, ONLY_SEPT.

**Pass T0 (game join).** `cat R/CLA-255_scripts/asof.jsonl R/CLA-352_scripts/g352.jsonl | jq -c -n '<body>' > R/CLA-444_scripts/g444.jsonl` (absolute paths both sides)
`reduce inputs as $r ({s:{},g:[]}; if $r.game_pk != null then .s[($r.game_pk|tostring)] += [{c:$r.csw_s, w:$r.sw_s, k:$r.k_s, b:$r.bf_exp}] else .g += [$r] end) | .s as $s | .g[] | ($s[(.pk|tostring)] // []) as $st | select(($st|length)==2) | {pk, y, d, tl, tp, tot, pc, pf, half, c2:(($st[0].c + $st[1].c)/2), w2:(($st[0].w + $st[1].w)/2), k2:(($st[0].k + $st[1].k)/2), cmin:([$st[0].c,$st[1].c]|min)}`

**Pass T1 to T4 (tail totals).** `jq -s -c '<body>' R/CLA-444_scripts/g444.jsonl`. T1: by season and `c2` tier: over rate against `tp`, NO Over close+7 bust against `pc[1]`, YES Over close-5 miss against `pf[0]`. T2: residual (bust - `pc[k-6]`) for high against low tier, k = 6, 7, 8, by season and pooled; two-group z with date-clustered SEs. T3: the same contrast on `k2`, `w2`, `cmin` (cuts from games up to 2024) and on `c2` inside the middle `k2` tercile. T4: the same on `cs2 = c2 - w2`.

**Pass R (right tail).** `legs350.jsonl` rows with `m`, `bid > 0`, `mid <= 0.15`; YES hit against mid by `csw` and `sw` tier and by half.

**Pass U (safer rung).** `legs350.jsonl` indexed by slate, game, pitcher, rung; for each 85c+ YES floor at rung 3 or higher, look up rung minus 1 for the same pitcher (with bid > 0); compare hit and mid.

**Pass W (calibration and walk-forward Brier).** Mid bands 85 to 88, 88 to 91, 91 to 94, 94 to 97, 97 and up; Brier of the mid; V12 excess learned on H1 is added to the H2 mids of V12 legs (capped at 0.995), and the H2 Brier is compared.

**Pass S (shadow rows).** Writes `shadow_cla444_postmortem_2026.jsonl`; fields as in report section 9.

## Traps met

- jq precedence: `map(select(f))|length/(length)` divides the length by itself. Wrap the numerator.
- `cd … && jq … > file` is refused. Use absolute paths on both sides of the redirect.
- The string "mlb" appears in non-MLB Kalshi multivariate tickers (`KXMVECROSSCATEGORY-S20262MLBAZK…`). Match `KXMLB` or `"sport":"mlb"`, not the bare substring.
