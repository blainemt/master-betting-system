# CLA-932 scripts: MLB-02 chase, walk-forward pass 4

Run 2026-12-30, 05:39 to about 06:00 PT, Claude Architect worker 7. Tools: inline `jq` only (the runner refuses `python3 script.py`, DuckDB and `jq -f`). Report: `../cla-932_walk_forward_validation_pitch_type_chase_vs_opponent_o_swing.md`.

Input for every pass: `../CLA-630_scripts/kp2.jsonl` (28,034 rung quotes of 2026 Kalshi strikeout ladders with the CLA-166 as-of chase twin `ch`, `fp`, `fo`). Fields: `date, gp, pid, r, y, b, a, m, ch, fp, fo`.

## Files

| File | What |
|---|---|
| `s932.jsonl` | 4,423 rows, one per starter-start: `fp, fo, ch, fx, nr` (rungs), `rmin, rmax, hits, EK` (sum of mids), `R` (sum of y − m), `Rhi` (rungs with m ≤ 0.25), `Rlo` (m ≥ 0.75), `Rmid`, `V` (sum of m(1 − m)). `Rt` equals `R` because every spread is ≤ 6c |
| `res_p1_ladder_sum.json` | P1: date-clustered OLS of the ladder-sum residual on each standardised feature; halves; tail sums |
| `res_p2_wf_offset.json` | P2: monthly expanding mid-offset logistic walk-forward for F90, F96, N90 |
| `res_p2b_wf_offset_all.json` | P2 for ALL rungs and right-tail rungs (mid ≤ 0.25); 10 Newton steps |
| `res_p3_asof_buckets.json` | P3: as-of tercile buckets and 3 × 3 cells for F90, F96, F9096, N90, N95; spread audit |
| `res_p4_selection_replay.json` | P4: walk-forward slate replays K2, K4, D8, D16 |
| `res_p5_equivalence.json` | P5: leg-level linear slopes per class with halves; adjacent-rung mass |
| `res_p6_leads_and_centring.json` | P6: low-`fp` flag by ask band and half; N90 low-`fo` by month; month-centred slopes |
| `res_p7_wf_ladder_sum.json` | P7: walk-forward version of P1 on `s932.jsonl` |
| `cla932_mlb02_wf.py` | Reference implementation (**not executed**) |

## Conventions

- Standardising constants: `ch/0.115`, `fp/0.09`, `fo/0.069`, `fx/0.0075` (start-level SDs).
- Classes: F90 `a >= 0.90`; F96 `a >= 0.96`; F9096; N90 `(1 - b) >= 0.90` with `p = 1 - m`, `h = 1 - y`; N95; RT `m <= 0.25`; ALL.
- Test months 2026-05 to 2026-09; training is every earlier month.
- All SEs cluster by `date`.

## Shared helpers (pasted inline at the head of each program)

```
def ols(x; y): (map(x)|add/length) as $mx | (map(y)|add/length) as $my | (map((x-$mx)|.*.)|add) as $sxx | ((map((x-$mx)*(y-$my))|add)/$sxx) as $b | (group_by(.date)|map(map((x-$mx)*((y-$my)-$b*(x-$mx)))|add|.*.)|add) as $v | {b:$b, se:(($v|sqrt)/$sxx), t:($b/(($v|sqrt)/$sxx)), n:length};
def cm(f): length as $n | (map(f)|add/$n) as $mu | (group_by(.date)|map(map(f-$mu)|add|.*.)|add|sqrt/$n) as $se | {m:$mu, se:$se};
def lg(p): (p/(1-p))|log; def sg(x): 1/(1+((0-x)|exp));
def clip(p): if p<0.005 then 0.005 elif p>0.995 then 0.995 else p end;
def fit($rows; $usex): reduce range(0;12) as $i ([0,0]; . as $ab | ($rows | map(sg(.o + $ab[0] + $ab[1]*.x) as $q | {g0:(.h-$q), g1:((.h-$q)*.x), w:($q*(1-$q)), x:.x})) as $t | (($t|map(.g0)|add) - $ab[0]) as $g0 | (($t|map(.g1)|add) - $ab[1]) as $g1 | (($t|map(.w)|add)+1) as $h00 | ($t|map(.w*.x)|add) as $h01 | (($t|map(.w*.x*.x)|add)+1) as $h11 | if $usex then ($h00*$h11 - $h01*$h01) as $det | [ $ab[0] + ($h11*$g0 - $h01*$g1)/$det, $ab[1] + ($h00*$g1 - $h01*$g0)/$det ] else [ $ab[0] + $g0/$h00, 0 ] end);
def cmr: length as $n | (map(.h)|add/$n) as $hit | (map(.p)|add/$n) as $p | (group_by(.date)|map(map(.h-.p)|add|.*.)|add|sqrt/$n) as $se | (map(.p*(1-.p))|add|sqrt/$n) as $nse | {n:$n, hit:$hit, p:$p, res:($hit-$p), se:$se, nz:(($hit-$p)/$nse)};
```

`fit` is a 2-parameter Newton solve for `logit P(h) = o + a + b x` with ridge penalty 1 on both parameters; `$usex = false` gives the intercept-only recalibration.

## Passes (each is one `jq -s -c '<helpers> <body>' kp2.jsonl > res_x.json`)

- **Extract** `s932.jsonl`: `group_by("\(.gp)_\(.pid)") | map({date:.[0].date, gp:.[0].gp, pid:.[0].pid, fp:.[0].fp, fo:.[0].fo, ch:.[0].ch, fx:(.[0].fp*.[0].fo), nr:length, rmin:(map(.r)|min), rmax:(map(.r)|max), hits:(map(.y)|add), EK:(map(.m)|add), R:(map(.y-.m)|add), Rhi:((map(select(.m<=0.25)|(.y-.m))|add) // 0), Rlo:((map(select(.m>=0.75)|(.y-.m))|add) // 0), Rmid:((map(select(.m>0.25 and .m<0.75)|(.y-.m))|add) // 0), V:(map(.m*(1-.m))|add)}) | .[]`
- **P1**: build the start rows as above, divide each feature by its SD (`zc, zp, zo, zx`), then `ols(.zc; .R)` etc. for `R`, `Rhi`, `Rlo`, `Rmid`, and for the two halves split at 2026-07-01.
- **P2**: `def wf(f): . as $all | ["2026-05","2026-06","2026-07","2026-08","2026-09"] | map(. as $mo | ($all|map(select(.mo < $mo) | . + {x:f})) as $tr | ($all|map(select(.mo == $mo) | . + {x:f})) as $te | fit($tr; false) as $c0 | fit($tr; true) as $c1 | $te | map(. + {q0:sg(.o+$c0[0]), q1:sg(.o+$c1[0]+$c1[1]*.x), b:$c1[1], a0:$c0[0]})) | add | {n, hit, p, Brier for p / q0 / q1, cm of the squared-error differences, fold slopes};` applied to `prep(sel; pf; hf) = map(select(sel) | {date, mo:.date[0:7], p:(pf), o:lg(clip(pf)), h:(hf), fp, fo, ch, fx:(.fp*.fo)})`.
- **P3**: for each test month, `tert($tr; f)` = the 1/3 and 2/3 order statistics of the feature over training legs of the class; bucket test legs; `cmr` per bucket and per `fp` × `fo` cell.
- **P4**: tight1 legs per start (`max_by(.r)` among `a >= 0.90`; `min_by(.r)` among `(1-.b) >= 0.90`), `x = ch/0.115`, walk-forward `q0`, `q1` per class, then `def cmp($k; kb; kt): group_by(.date) | map(select(length>=$k) | (sort_by(kb)|.[0:$k]) as $b | (sort_by(kt)|.[0:$k]) as $t | {bh, th, sw})`. Keys: K2/K4 `[0-.ask,.r,.pid]` against `[0-.q1,.r,.pid]`; D8/D16 one leg per start (`max_by(.p)`), `[0-.p,.r,.pid]` against `[0-.q1,.r,.pid]`; `D16_q` uses `max_by(.q1)` and `[0-.q0,…]` against `[0-.q1,…]`.
- **P5**: `ols(.ch/0.115; .h-.p)` etc. per class, plus halves. Adjacent-rung mass: per start `sort_by(.r)`; for a floor rung `i` with `0.90 <= a < 0.96`, `m[i-1] - m[i]`; for a ceiling rung, `m[i] - m[i+1]`.
- **P6**: flag `fp < 0.022` within ask bands `[0.90,0.92) … [0.96,1.01)`; N90 with the as-of lower-third `fo` cut per test month; month-demeaned features (`dch`, `dfp`, `dfo`) through `ols`.
- **P7**: on `s932.jsonl`, per test month fit `R = my + b (x − mx)` on earlier months; test squared error for 0, `my`, and the tilt; `cm` of the differences.
- **Exact tests**: `jq -n 'def lc($n;$k): (($n+1)|lgamma) - (($k+1)|lgamma) - (($n-$k+1)|lgamma); [range(6;10) as $k | ((lc(9;$k) + lc(157;46-$k) - lc(166;46)) | exp)] | add'` (0.0144); full season 184/9/60 gives 0.0344; the 12-leg cell (4+ of 9 misses) gives 0.0017.

## Traps

- `kp2.jsonl` holds only tight quotes (largest spread 5c), so a "tight spread" sensitivity is a no-op.
- Feature means drift up through 2026 even after CLA-166 centring; as-of thirds put about 44% of late-season legs in the top bucket. Month-centred slopes agree with the raw ones.
- Rungs of one start are comonotone. Never read a rung-level `nz` as a test statistic; use the date-clustered SE or one leg per start.
- The class-level NO-ceiling deficit (−1.0 point at 90c+) leaks into any single bucket's residual. Always compare a bucket with the rest of its class, not with the mid alone.
