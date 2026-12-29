# CLA-772 scripts and extracts

Claude Architect worker 8, 2026-12-28, 10:06 to about 10:45 AM PT. Supports `../cla-772_live_and_sharp_market_integration_follow_through_on_report_c.md`.

Research only. Inline one-line `jq` with absolute paths. No SQLite database, `-wal`/`-shm`, parquet file, protected app, network call, order or RFQ. No production file edited, no daemon touched, no git state changed. Every graded outcome is from a game on or before Dec 26, 2026. `tk740.jsonl` already drops any ticket holding a 26DEC27+ leg; `l765.jsonl` holds placed legs on games Dec 3–26 only. The 15 RFQ receipts read for `q4` are all Dec 26 slates with Dec 26 legs (D26LATE_BIG_PROT_5 is not among them).

`R` = `/workspace/master-betting/research/claude_architect/reports` (shorthand only; type full paths).

## Inputs (all read-only)

| File | Rows | Use |
|---|---:|---|
| `R/CLA-740_scripts/tk740.jsonl` | 264 tickets (241 with fill/posted `r`) | ticket fill ratio, posted multiple `1/ap`, legs, classes |
| `R/CLA-765_scripts/l765.jsonl` | 10,953 placed legs | per-leg lead (min to start, negative = in play), tracker quote age, 60-min steam (`mnow`,`m60`), news in flight `nkall`, re-buy after rise `rw1`, `r96`, placer mid `p2` |
| `data/real_bets/2026-12-26_*.json` (15 with `rfq_attempts`) | 15 | maker quote depth |

## Outputs

| File | What |
|---|---|
| `tkj772.jsonl` | 264 tickets + per-ticket live features from l765 (`m` matched legs, `nlive`, `minlead`, `medlead`, `medage`, `nstm`, `nstm3`, `nnk`, `nrw`, `ntight`, `np96`, `nprot`, `nnc`). 219 tickets with `r` have leg features |
| `q1_fill_state.json` | 1-regressor fill model (train Dec 1–22) and residual factor by state |
| `q2_fill_model.json` | 1- vs 2-regressor fill model, walk-forward RMSE |
| `q3_class_state.json` | CLA-740 classes × lead / age / steam / news / rise, contract-first, game-clustered t vs placer mid |
| `q4_rfq_depth.jsonl` | Dec 26 RFQ depth: quotes per RFQ, best and second-best payout |
| `q5_fill_state_f2.json` | residual factor by state under the 2-regressor model |
| `q6_post_ceiling_tradeoff.jsonl` | arithmetic: posted = k × target, implied legs, predicted fill, P(hit), EV |
| `q7_shared_no_state.json` | shared-NO (S1) vs unshared NO, by period, phase, steam, class |
| `q8_ticket_swap_wf.json` | Dec 23–26 tickets, expected wins with Dec 1–22 class gaps: price / class / swap *PROT<96 / swap all flagged |
| `cla772_live_fill_gate.py` | stdlib prototype, **not executed** (runner refuses `python3`) |
| `multiple_testing_ledger.jsonl` | 25 look families |

## Programs (as run)

`tkj772.jsonl`:
```
cat R/CLA-740_scripts/tk740.jsonl R/CLA-765_scripts/l765.jsonl | jq -n -c 'reduce inputs as $r ({T:{},L:{}}; if ($r|has("legs")) then .T[$r.tk] = ($r|del(.legs) + {np96:($r.legs|map(select(.prot and .side=="yes" and 0.96 > .a))|length), nprot:($r.legs|map(select(.prot))|length), nnc:($r.legs|map(select(.s=="ncaab"))|length)}) else .L[$r.ticket] += [{lead:$r.lead, age:$r.age, qc:$r.qc, mn:$r.mnow, m6:$r.m60, nk:$r.nkall, rw:$r.rw1, T:$r.T, cls:$r.cls, y:$r.y, p2:$r.p2}] end) | .L as $L | .T | to_entries | map(.value + {tk:.key} | . as $t | ($L[$t.tk] // []) as $g | . + {m:($g|length), nlive:($g|map(select(.lead != null and .lead < 0))|length), nlead:($g|map(select(.lead != null))|length), minlead:($g|map(.lead|select(. != null))|min), medlead:(...median...), Tp:($g|map(.T|select(. != null))|min), nage:(...), medage:(...median...), nstm:(...), nstm3:(... |mnow-m60| > 0.0299 ...), nnk:(...), nrw:(...), ntight:(... qc=="TIGHT" ...)}) | .[]' > R/CLA-772_scripts/tkj772.jsonl
```
(`...median...` = `sort|if length>0 then .[length/2|floor] else null end`.)

`q1` (1-regressor): `map(select(.r>0 and .ap>0)) | x = log(1/ap), yv = log r, tr = d < "2026-12-23"`; OLS on train; residual `e`; per group `fac = exp(mean e)`, `se` = SD/√n of `e`; groups: in-play share, min lead, median age, *PROT<96 share, leg count, news, re-buy.

`q2` (2-regressor): closed-form OLS on `x1 = log posted`, `x2 = log n`, train Dec 1–22; test RMSE of `log r` on Dec 23–26 against f1 and a train-mean null.

`q3`:
```
jq -s -c 'map(select(.y != null and .p2 != null and .T != null)) | group_by(.d+"|"+.tk) | map(min_by(.T)) | map(. + {K:(if .r96 then "A_prot96" elif .sport=="ncaab" then "B_ncaab" else "C_resid" end), e:(.y - .p2)}) | def cl: ... game-clustered mean and t ...; def G(f): group_by(.K) | map(.[0].K as $k | {K:$k, cells:(group_by(f)|map({b:(.[0]|f)} + cl))}); {lead:G(...), age:G(...), steam:G(...), news:G(if .nkall then "inflight" else "none" end), rise:G(if .rw1 then "rebuy_after_rise" else "none" end)}' R/CLA-765_scripts/l765.jsonl
```
Lead buckets: >180, 60–180, 0–60, live 0–20, live >20 (min). Age buckets: ≤30, 31–90, 91–240, >240. Steam: `mnow − m60` beyond ±0.0299.

`q7`: share = distinct tickets carrying the slate-contract / distinct tickets that slate; contract-first by earliest `T`; NO side, `p2 < 0.95`, not `r96`, not NCAAB; S1 = share > 0.20.

`q8`: classes in order A *PROT<96 (`r96`), B NCAAB, C live 0–20 *PROT/alt-spread NO, D shared NO, E residual. Train gaps (contract-first, Dec 1–22) applied per copy to Dec 23–26 tickets; probabilities clipped to [0.01, 0.999].

`q6`: `n = log P / −log a`; `r = exp(0.839 − 0.398 log P + 0.184 log n)`; `P(hit) = (1/P)(1 + 0.005/a)^n`; EV = fill·P(hit) − 1.

## Check values

- tkj772: 264 tickets; 241 with `r`; 219 with `r` and leg features; 41 with any in-play leg.
- f1 train: a 1.314, b −0.369. f2 train: a 0.839, b1 −0.398, b2 0.184. Test RMSE f2 0.432, f1 0.465, null 0.552.
- q8: 84 test tickets, 3,436 copies; expected wins 3.558 price, 3.498 class, 4.256 swap *PROT<96, 5.333 swap all.

## Traps

- `l765.lead` is null for 2,310 of 10,953 legs (no start time); those tickets fall into `na`.
- `l765` has no tracker age or steam for any *PROT leg (CLA-765), so every *PROT age/steam cell is `na`.
- C_live020 has no Dec 1–22 contract, so `q8` applies no correction to its 13 test copies.
