# CLA-656 scripts: Simulation & Correlation × live/sharp integration

Run from `/workspace/master-betting`. Every pass was a read-only one-line jq program over JSON/JSONL extracts. No SQLite, no network, no orders, no RFQs. `python3 -c` needed approval in this runner, so `cla656_simcorr_live_gate.py` is a prototype that **has not been run**. The jq shadow stage (S1) is the reference implementation.

Holdout: every graded row is from a game before Dec 27, 2026. The only Dec 28 file read, `data/prewarm_pool/latest_pool.json` (04:31 PT), holds quotes only.

## Inputs reused

| File | From | Rows |
|---|---|---|
| `reports/CLA-635_scripts/st635.jsonl` | CLA-635 | 29,674 graded tracker legs with First, H (last quote at least 60 min before tip) and Last mids, widths and injury labels |
| `reports/CLA-628_scripts/half_nba.jsonl` | CLA-628 | 688 NBA team-games with per-player first- and second-half points |
| `reports/CLA-605_scripts/ht_legs.jsonl` | CLA-605 | 1,393 NBA threes legs still open at the half, with the halftime Poisson `p1` and the pregame mid |
| `reports/CLA-644_scripts/j644.jsonl` | CLA-644 | placed legs with class, ask, result and placement horizon `hz` (minutes to tip; negative means in play) |

## Outputs

| File | What |
|---|---|
| `x656.jsonl` | 27,322 legs (H and L widths at most 5¢) with over-direction `o` (YES = +1, NO = −1; spread and ML signed toward the first team in the event code), team key `tm` and unit key `pk` |
| `c656.jsonl`, `c656h.jsonl` | Target legs with same-group drift of other units: `Dt` (team, ladder or side group), `Do` (opponent team), `own` flat or moved, `e` = over-residual. `c656` uses the final window H→L; `c656h` uses the steam window F→H, at least 2 h |
| `p1_directional_contagion_final_window.json` | P1: slope of the own over-residual on group drift, H→L |
| `p2_directional_contagion_steam_window.json` | P2: the same for F→H, with outcomes against the H mid |
| `p3_date_factor.json` | P3: date-level over factor; variance ratio against the game-clustered null, correlation with date drift, lag-1 |
| `ht656_nba.jsonl` | 2,347 NBA player-games (ppg at least 10, at least 5 prior games) with as-of `ppg`, `p2g`, H1/H2 points, team halftime margin `m1` |
| `p4_nba_h2_state_dependence.json` | P4: H2 residual mean by halftime state, and teammate and opponent ρ after removing state means |
| `p4b_state_means_halves.json` | P4b: state means split at Nov 25 |
| `p5_halftime_threes_state_dependence.json` | P5: halftime threes `p1` calibration by blowout, and same-game ρ conditional on `p1` |
| `p6_wf_h2_points_state_model.json` | P6: walk-forward OLS for H2 points, M0 (prior H2 mean, H1 surprise), M1 (+ lead ≥ 18, trail ≥ 18, close lead), M2 (+ \|m1\|/10) |
| `pl656_nba_state.jsonl` | 2,654 placed NBA legs joined to realized halftime state |
| `p7_placed_nba_by_halftime_state.json` | P7: placed legs hit vs ask by class × halftime state (an ex-post attribution, not a gate) |
| `shadow_cla656_pool_20261228_0431.jsonl` | S1: shadow verdicts for all 171 legs of the Dec 28 04:31 PT pool |
| `cla656_simcorr_live_gate.py` | Unexecuted Python port of S1, plus the ticket lint, the live-state shadow re-price and the Dabble 16 beta-binomial |

## Key programs (bodies as run; absolute paths shortened)

Extract `x656.jsonl`:

```
jq -c 'select(.hw < 0.0501 and .lw < 0.0501) | (.l|split(":")[0]|split("-")) as $p | ($p[1][7:]) as $ev | ($p[2]) as $seg | (if .m=="total" then "TOT" elif .m=="spread" or .m=="moneyline" then ($seg|gsub("[0-9]";"")) else $seg[0:3] end) as $tm | (if .m=="spread" or .m=="moneyline" then (if ($ev|startswith($tm)) then 1 else -1 end) else 1 end) as $tdir | {l, s, m, sd, g, d, y, fm, hm, lm, fw, hw, lw, hl, fh, hh, tm:$tm, pk:(if .m=="total" then ("T"+$seg) elif .m=="spread" then ("S"+$seg) elif .m=="moneyline" then ("M"+$seg) else ($seg|gsub("[0-9]";"")) end), o:((if .sd=="yes" then 1 else -1 end) * $tdir)}' CLA-635_scripts/st635.jsonl
```

Steam-window drift `c656h.jsonl` (P2 input). The P1 version is the same with `ol = (lm−hm)·o`, target filter `hl ≥ 30`, and `e = (y−lm)·o`:

```
jq -s -c 'map(. + {gk:(if .m=="total" then "TOT" elif (.m=="spread" or .m=="moneyline") then "SIDE" else .tm end)}) | group_by(.g) | map(. as $G | ($G | map(select(.fw<0.0501)) | group_by([.gk,.pk]) | map({gk:.[0].gk, pk:.[0].pk, oh:(map((.hm-.fm)*.o)|add/length)})) as $U | $G[] | select((.fh-.hh)>=2 and .fw<0.0501 and .hm>=0.80 and .hm<=0.97) | . as $r | ($U|map(select(.gk==$r.gk and .pk!=$r.pk))) as $T | ($U|map(select(.gk!=$r.gk and ($r.gk!="TOT") and ($r.gk!="SIDE") and .gk!="TOT" and .gk!="SIDE"))) as $O | $r + {nt:($T|length), Dt:(if ($T|length)>0 then ($T|map(.oh)|add/length) else null end), Do:(if ($O|length)>0 then ($O|map(.oh)|add/length) else null end), own:(if ((.hm-.fm)|fabs)<0.01 then "flat" else "moved" end), ownv:((.hm-.fm)*.o), e:((.y-.hm)*.o)}) | .[]' x656.jsonl
```

P1 and P2 statistics: group by `[s, mk, own]`. The centred slope is `b = Σ(D−D̄)(e−ē)/Σ(D−D̄)²`. Its game-clustered SE is `sqrt(Σ_g(Σ_i(D−D̄)(e−ē−b(D−D̄)))²)/Σ(D−D̄)²`. Buckets on `Dt`: at most −2¢, between, at least +2¢. The z statistic is game-clustered.

P3: per sport, `e` is centred on the sport mean. Per date, `F` is the mean of game-mean residuals and `V0 = Σ_g ē_g²/G²`. `VR = ΣF²/ΣV0`. Correlations are taken across dates.

P4 rows `ht656_nba.jsonl`: from `half_nba`, team H1 points = Σ `c1[*][1]` and `m1` = team minus opponent. The as-of player history comes from a `reduce` over rows sorted by `dt`; `ppg` and `p2g` are means of strictly earlier games.

P6 walk-forward: Gauss–Jordan OLS (ridge 1 on non-intercept terms). Fold 1 trains on games before Nov 20 and tests Nov 20 – Dec 4. Fold 2 trains before Dec 5 and tests Dec 5–26. The report gives ΔMSE against M0 with game-clustered SE. M1 coefficients (fold 2): lead ≥ 18 −1.489, trail ≥ 18 −0.979, close lead +0.629.

S1 shadow stage: the body is in the report (§7.2). Summary pass:

```
jq -s -c '{n:length, verdict:(group_by(.verdict)|map([.[0].verdict,length])), blocks:([.[].block[]]|group_by(.)|map([.[0],length])), flags:([.[].flag[]]|group_by(.)|map([.[0],length])), qc:(group_by(.quote_class)|map([.[0].quote_class,length])), games:(map(.game_key)|unique|length)}' shadow_cla656_pool_20261228_0431.jsonl
```

## Check values (golden)

- `x656.jsonl` 27,322 rows; `c656.jsonl` 10,663; `c656h.jsonl` 5,835; `ht656_nba.jsonl` 2,347; `pl656_nba_state.jsonl` 2,654.
- P2 NBA prop own-flat: n 2,037, 84 games, b 0.882 (SE 0.834).
- P3 VR: NBA 1.01, NCAAB 1.26, NHL 0.72.
- P4 opponent ρ: close 0.026 (SE 0.015), mid 0.058 (0.020), blowout 0.094 (0.040).
- P6 fold-2 ΔMSE: M1 −0.256 (SE 0.158), M2 −0.323 (SE 0.169); fold-1 M1 +0.461 (SE 0.545).
- S1: 171 legs → BLOCK 122, HOLD_REQUOTE 49; 14 games.

## Runner notes

- `map(select(.o==1))|length/length` divides the filtered length by itself: 0/0 on an empty filter. Write `((map(select(.o==1))|length) / length)`.
- Commands joined with `;` and containing `head` or `git -C` needed approval. Run them as separate calls.
