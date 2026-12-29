# CLA-779 scripts — live/sharp/news layer on `cla727.leg_rules.v1`

Supports `../cla-779_live_and_sharp_market_integration_follow_through_on_report_c.md`. Claude Architect worker 7, 2026-12-28.

- Every pass is a one-line inline `jq` program with absolute paths. `python3` cannot run in this runner, so `cla779_live_layer_v1.py` is an **unexecuted** stdlib prototype with synthetic asserts.
- No SQLite database, network call, order, RFQ or dry-run. Graded rows are Dec 3–26 only (holdout sealed). `data/prewarm_pool/latest_pool.json` (10:27 AM PT build, rewritten 10:38:15 AM PT mid-run) and `data/prewarm_pool/odds_cache/*.json` were read for quotes, timestamps and field coverage only.
- `R` = `/workspace/master-betting/research/claude_architect/reports`.

## Files

| File | What |
|---|---|
| `l779.jsonl` | 10,953 placed ticket-legs (CLA-765 `l765.jsonl`) + cla727 verdict `kv` (first failing of K8, K0, K1, K2, K10, K3, K4, else PASS), steam `sc` in half-cents, fold, player key `pl`, booster flag |
| `p1_nocl_live_cells.json` | NO-ceiling K-pass unique contracts × live cell × fold vs placement price `p` |
| `p2_ticket_ew_live_gates.json` | Ticket expected-wins counterfactual, live gates stacked on K1+K2+K10 |
| `p2b_steam_gate_attribution.json` | Which tickets carry the steam-gate gain |
| `p3_pair_corr_news_steam.json` | Different-player same-game pair residual correlation by news/steam state |
| `p4_inplay_k_window.json` | In-play legs by K verdict × class × minutes into play |
| `p5_age90_strat.json` | Quote age > 90 min, stratified within date × series |
| `p6_wf_age_offset.json` | Walk-forward Brier of a quote-age offset |
| `p7_pool_1038_shadow.json` | K + live tags on the 10:38:15 AM PT Dec 28 pool rebuild (no results). The pool was rewritten mid-run from its 10:27 build; lead is taken from `generated_pt` |
| `multiple_testing_ledger.jsonl` | 78 tests, 0 promotions |
| `cla779_live_layer_v1.py` | Shadow live layer `cla779.live_layer.v1` (not executed) |

## Programs (as run)

l779 build:
```
jq -c 'def bst: (.cls=="TAIL_TOTAL_NO" or .cls=="ALT_SPREAD_NO" or .cls=="TOTAL_FLOOR_YES"); (if .mid!=null then .mid else .p2 end) as $m | (if (.mnow!=null and .m60!=null) then ((.mnow-.m60)*200|round) else null end) as $sc | (if .sport=="ncaab" then "K8" elif $m==null then "K0" elif .cls=="STD_PROP_YES" then "K1" elif (.cls=="PROT_FLOOR_YES" and $m<0.96) then "K2" elif (.cls=="PROP_CEILING_NO" and .lead!=null and .lead<=0 and $m<0.90) then "K10" elif (.cls=="PROP_CEILING_NO" and $m<0.85) then "K3" elif (bst and $m<0.90) then "K4" else "PASS" end) as $kv | {ticket, tag, d, tk, sd, sport, cls, game, y, p:.p2, m:$m, a, b, qc, lead, sc:$sc, age, tmN, tmK, live020, T, kv:$kv, fold:(if .d<="2026-12-15" then "dev" else "test" end), pl:(.tk|split("-")[2]|gsub("[0-9]";"")), bst:bst}' R/CLA-765_scripts/l765.jsonl > R/CLA-779_scripts/l779.jsonl
```

Cell helper (P1, P4): unique contract = first placement by `T` within `d|tk|sd`; residual `y − p`; game-clustered SE.
```
def cl: (length) as $n | if $n<5 then {n:$n} else (map(.y-.p)|add/$n) as $r | {n:$n, g:(map(.game)|unique|length), hit:..., p:..., r:($r*1000|round/10), se:((group_by(.game)|map(pow((map(.y-.p)|add) - length*$r;2))|add|sqrt)/$n*1000|round/10), brier:...} end;
```
P1 cells: steam blind (`sc==null`), against 2c (`sc<=-4`), flat, with 2c (`sc>=4`); news in flight (`tmK==false`), seen (`tmK==true`), any team news (`tmN>=1`); lead >6 h, 1–6 h, 0–1 h, in play 0–20, in play >20, unknown; quote age >90 / ≤90.

P2 counterfactual (CLA-727 method): per ticket, flagged legs are replaced by a same-price leg hitting with `p` (fallback ask, then 0.85); expected wins = Σ tickets Π(unflagged y) × Π(flagged p). Gates: SA2 `sc<=-4`, SW2 `sc>=4`, NIF `tmK==false`, E20 `-20<=lead<=0`, IP `lead<=0`, AGE90 `age>90`, L6H `lead>360`, LU `lead==null`.

P3 pairs: unique player-prop contracts (PROT_FLOOR_YES, STD_PROP_YES, PROP_CEILING_NO; non-NCAAB), all different-player pairs in a game. `r = Σ e_i e_j / Σ (e_i² + e_j²)/2`, SE by game linearisation `sqrt(Σ_g (S_g − r D_g)²)/D`. News state = `tmN>=1` on both / one / neither leg; steam state = `sc<=-2` on both / one / neither.

P5: within `d|series` strata that contain both arms, weighted difference (weight `n1 n0/(n1+n0)`, binomial variance) of `y − p` for `age>90` minus `age<=90`.

P6: expanding window over dates (first 6 dates train-only, test dates Dec 16–26), offset per arm `Σ(y−p)/(n+50)` from training, `p' = clip(p + o)`, ΔBrier = Brier(p) − Brier(p'), game-clustered SE.

P7 pool stage: K0 slate date Dec 28, K2 *PROT mid ≥ 0.96 and width ≤ 5¢, K4 booster mid ≥ 0.90, width ≤ 3¢, `|best_p − mid| ≤ 0.03`; live tags L0 start source, L4 timing (lead from the file's own `generated_pt`, `(.generated_pt[0:19]+"Z"|fromdateiso8601) + 8*3600`, i.e. 18:38:15Z), L3 NHL goalie hold. NCAAB removed.

## Check values

- l779: 10,953 rows; PASS 3,466 placements on 189 tickets; NO ceilings 3,132 of them (1,633 unique contracts).
- P2 baseline K2 7.35 (matches CLA-697), K2+K1 8.85 (CLA-727 reports 9.22 because its K1 also covered NCAAB unprotected YES and used `pr` fallback).
- P6: 617 test legs on 7 dates, ΔBrier +0.00067 (SE 0.00059).
