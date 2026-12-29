# CLA-683 scripts: walk-forward follow-through on CLA-656 (pass 2)

Run from `/workspace/master-betting`. Every pass was a read-only, one-line jq program over JSON/JSONL extracts. No SQLite, no network, no orders, no RFQs, no production edits. Holdout: every graded row is from a game before Dec 27, 2026. `live_game/capture/2026-12-27.jsonl` was deliberately excluded from the state extract.

## Inputs reused

| File | From | Rows |
|---|---|---|
| `reports/CLA-656_scripts/x656.jsonl` | CLA-656 | 27,322 tracker legs with First/H/Last mids, widths, over-direction `o`, unit key `pk` |
| `reports/CLA-656_scripts/ht656_nba.jsonl` | CLA-656 | 2,347 NBA player-games with as-of `ppg`, `p2g`, H1/H2 points, halftime margin `m1` |
| `reports/CLA-628_scripts/half_nba.jsonl` | CLA-628 | 688 NBA team-games (final scores, home/away) |
| `reports/CLA-644_scripts/j644.jsonl` | CLA-644 | 7,272 placed legs; 156 NBA legs placed in play (`hz` < 0) with fill time `pt` |
| `research/live_game/capture/2026-12-0*/1*/2[0-6].jsonl` | live tape | NBA `live_state_v1` rows, Dec 9–26 |

## Outputs

| File | What |
|---|---|
| `cm683.jsonl` | x656 legs plus per-unit co-move: `dxl`/`dxf` = signed drift of the single most-moved other unit in the same group (H→L / F→H), `dml`/`dmf` = group mean (CLA-656 Dt), `gml`/`gmf` = max abs leg move in the game |
| `w1_comove_walkforward.jsonl` | W1: one-parameter logit offset `logit(y) = logit(mid) + b·dx` (dx in cents), fitted on earlier dates, scored on 3 later blocks; `dBrier_x1e4` = Brier(mid) − Brier(model), so positive means the offset helped |
| `w2_requote_by_class.jsonl` | W2: class × half × game-moved (3¢+) hit, mean fresh (L) and stale (H) mid, Brier at each |
| `w3_eligibility_crossings.jsonl` | W3: legs that cross the 90¢ / 96¢ eligibility line between stale and fresh mid |
| `w5_bucket_calibration_folds.jsonl` | W5: class × mid bucket × chronological fold calibration (n ≥ 30) |
| `nba_state.jsonl` | 15,348 slim NBA live-state rows (event, fetch epoch, period, seconds left, home margin) |
| `live683.jsonl` | 156 placed in-play NBA legs; 104 joined to the last state row at most 600 s before the fill (15 games) |
| `ht683_nba.jsonl` | ht656 rows plus as-of team quality: `tq`/`oq` = mean final margin of each team over strictly earlier dates, `home` |
| `w4_p6_teamquality_walkforward.jsonl` | W4: 3-fold walk-forward OLS for H2 points: M0, M1 (state dummies), M3 (M0 + team quality + home), M4 (M1 + team quality + home) |

## Key programs (bodies as run, paths shortened)

Co-move panel `cm683.jsonl`:

```
jq -s -c 'map(. + {gk:(if .m=="total" then "TOT" elif (.m=="spread" or .m=="moneyline") then "SIDE" else .tm end)}) | group_by(.g) | map(. as $G | ($G | group_by([.gk,.pk]) | map({gk:.[0].gk, pk:.[0].pk, ohl:(map((.lm-.hm)*.o)|add/length), ohf:(map(select(.fw<0.0501))|if length>0 then (map((.hm-.fm)*.o)|add/length) else null end)})) as $U | ($G | map((.lm-.hm)|fabs) | max) as $gml | ($G | map(select(.fw<0.0501)) | map((.hm-.fm)|fabs) | max) as $gmf | $G[] | . as $r | ($U|map(select(.gk==$r.gk and .pk!=$r.pk))) as $T | ($T|map(select(.ohf != null))) as $TF | {s,m,sd,d,g,y,fm,hm,lm,o,fw,hl,fh,hh,pk,tm,gk, nt:($T|length), dxl:(if ($T|length)>0 then ($T|max_by(.ohl|fabs)|.ohl) else null end), dml:(if ($T|length)>0 then ($T|map(.ohl)|add/length) else null end), dxf:(if ($TF|length)>0 then ($TF|max_by(.ohf|fabs)|.ohf) else null end), dmf:(if ($TF|length)>0 then ($TF|map(.ohf)|add/length) else null end), gml:$gml, gmf:$gmf}) | .[]' x656.jsonl
```

W1 walk-forward (fit: 25 Newton steps, ridge 1 on b; folds test Dec 10–13, Dec 14–19, Dec 21–25, train = all earlier dates; HL targets have L mid 0.80–0.985; FH targets need F width ≤ 5¢ and F→H ≥ 2 h; `flat` = own move under 1¢):

```
def lg(p): (if p < 0.005 then 0.005 elif p > 0.995 then 0.995 else p end) as $q | (($q/(1-$q))|log); def sg(z): 1/(1+((0-z)|exp)); def fit(R): reduce range(0;25) as $i (0; . as $b | (R | map(. as $r | sg($r.z + $b*$r.x) as $p | [($r.y-$p)*$r.x, $p*(1-$p)*$r.x*$r.x]) | [(map(.[0])|add), ((map(.[1])|add)+1)]) as $gh | ($b + $gh[0]/$gh[1]));
```
(full body: see the report §3.1 description; the per-fold `ev` computes game-clustered SE of the per-leg Brier difference.)

Eligibility crossings (W3): `st` = stale mid (H for HL, F for FH), `fr` = fresh mid; cell = both / stale_only / fresh_only at threshold 0.90 or 0.96; z = Σ(y − p)/sqrt(Σp(1−p)).

Cross-game 90%+ residual ρ (§3.4): one leg per (game, class) = the highest L mid; per date, pair sum `(S² − Q)/2` over residuals `e = y − mid` and weight `((Σ√v)² − Σv)/2` with `v = mid(1 − mid)`; ρ = Σc/Σw, date-clustered SE `sqrt(Σ(c − ρw)²)/Σw`.

Live join (`live683.jsonl`): ESPN → Kalshi codes GS→GSW, NO→NOP, NY→NYK, SA→SAS, UTAH→UTA, WSH→WAS; key = away+home Kalshi codes = `gk[7:]`; state = latest row with `pt − 600 < ts ≤ pt`; team = first 3 chars of the ticker player segment; `mt` = that team's margin.

Team quality (`ht683_nba.jsonl`): team-games grouped by `dt`; every row in a `dt` group reads the accumulator before any row in that group updates it, so an opponent's same-night result never leaks in.

W4 OLS: Gauss–Jordan on XᵀX (ridge 1 on non-intercept terms). Regressors: M0 `[1, p2g, h1s]`, `h1s = p1 − (ppg − p2g)`; M1 adds `L18 = m1 ≥ 18`, `T18 = m1 ≤ −18`, `CL = 0 < m1 < 10`; M3 = M0 + `(tq − oq)/10`, `home`; M4 = M1 + the same two. Folds: test Nov 20–Dec 4, Dec 5–14, Dec 15–26, train = earlier dates.

## Check values (golden)

- `cm683.jsonl` 27,322; `nba_state.jsonl` 15,348; `live683.jsonl` 156 (104 joined, 15 games); `ht683_nba.jsonl` 2,347.
- W1 NBA HL flat pooled: n 4,740, dBrier −0.4e-4 (SE 0.3e-4).
- W3 HL 0.90: both 8,543 / fresh_only 332 / stale_only 236.
- Cross-game ρ at 90%+: all 0.002 (SE 0.005); ex-NCAAB 0.008 (SE 0.010).
- W4 fold 3: M1 vs M0 −0.347 (SE 0.160); M4 vs M3 −0.315 (SE 0.163). Pooled 3 folds M1 vs M0 −0.096 (SE 0.156).
- Live close bucket: 82 legs, 11 games, −7.6 pp vs ask (game-clustered SE 3.9 pp).
- ht656 and half_nba: 0 duplicate (team, dt) keys and 0 duplicate (game, player) keys.
