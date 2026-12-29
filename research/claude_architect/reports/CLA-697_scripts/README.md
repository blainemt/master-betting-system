# CLA-697 scripts — walk-forward follow-through on CLA-650 (pass 2)

Claude Architect worker 6, 2026-12-28. Supports `../cla-697_walk_forward_validation_follow_through_on_report_cla_650_liv.md`.

- Input: `../CLA-650_scripts/j650.jsonl` (10,953 placed ticket-legs, Dec 3–26; no Dec 27+ results). Today's pool was read for fields only.
- Every pass was a one-line inline `jq -s` program on that file, called by absolute path. No Python, SQLite, network, order or RFQ was used.
- `cla697_found_live_v11.py` is an **unexecuted** stdlib prototype of the v1.1 amendments.
- `J` below stands for `/workspace/master-betting/research/claude_architect/reports/CLA-650_scripts/j650.jsonl`.

## Shared definitions (prefix of every program)

```
def cl(f): (length) as $n | if $n==0 then {n:0} else (map(f)|add/$n) as $m | (group_by(.game)|map((map(f)|add) - (length*$m))|map(.*.)|add|sqrt/$n) as $se | {n:$n, g:(map(.game)|unique|length), hit:((map(.y)|add/$n)*1000|round/10), mp:((map(.p2)|add/$n)*1000|round/10), r:($m*1000|round/10), se:($se*1000|round/10), br:((map((.y-.p2)*(.y-.p2))|add/$n)*10000|round/10000)} end;
def live: (.lead!=null and .lead<=0);
def isprop: (.cls|test("PROP|PROT"));
def R: {g2:(.cls=="STD_PROP_YES"), g3m:(isprop and (live|not) and .fM), g3i:(isprop and (live|not) and .sport=="nba" and .fI), g4:(live and .fA), g10:.fM, s1:((live|not) and .nq!=null and .nq>0 and .m60==null), ne:(.nq==null or .nq==0 or .m60==null), blk650:((live and .fA) or .fM), live:live, prot96:(.cls=="PROT_FLOOR_YES" and .p2!=null and .p2<0.96), livece:(live and .cls=="PROP_CEILING_NO")};
```

## Passes

- **T1** per rule: `map(select(.p2!=null)) as $A | [rules] | map(. as $k | {rule:$k, on:($A|map(select(R[$k]))|cl(.y-.p2)), off:($A|map(select(R[$k]|not))|cl(.y-.p2))})[]`
- **T2** class × band × rule: legs with `p2>=0.80`, band `p90` if `p2>=0.9` else `p80_90`, rules blk650/ne/s1/live. Cells with fewer than 20 flagged legs dropped.
- **T3** two folds: fold = dev if `d<"2026-12-16"` else test. `diff` = flagged r − unflagged r, SE = sqrt(se1² + se0²). Null if either side has fewer than 20 legs or flagged games < 4.
- **T4** expanding filter: for each test date D ≥ Dec 16, on rows with `d<D`, z = (r_on − r_off)/sqrt(se_on² + se_off²). Block flagged rows on D if n_on ≥ 30 and z ≤ −2. Report the blocked legs' hit, mean p and r, and the all-leg vs kept-leg hit and r.
- **T5** ticket counterfactual: `group_by(.ticket)`. For each rule, keep = all unflagged legs have y = 1; pc = Π over flagged legs of (p2 // pr // 0.85). Expected wins = Σ (keep ? pc : 0).
- **T6** S650-1: pregame legs with `nq>0`. Cuts by sport, fold, `unique_by(.tk+.sd)`, excluding game `26DEC11SASBOS`, by class, and `mnow − p2`.
- **T7** calibration on the test fold at 80¢+: `group_by([band, ne?"NE":"FOUND", live?"L":"P"])`. Stratified: pregame 85–90¢ excluding NCAAB, strata `d|sport|cls`, weight n1·n0/(n1+n0), variance w²·0.12·(1/n1 + 1/n0). Walk-forward offset: δ = Σ(y − p2)/(n + 50) on NE rows with `d<D`, q = clip(p2 + δ), ΔBrier = mean[(y−p)² − (y−q)²], game-clustered.
- **T8** in-play quote age: `lead<=0`, sport ≠ ncaab. Buckets by `age`: null, ≤ 1, 1–5, 5–20, > 20 minutes.
- **T9** pool: `jq '.legs | group_by([.sport,.leg_type,.side]) | map({n, mp_null, inj_null, onesided:(side_bid<0.30), wide:(ask−bid>0.05), ask96, prot, start_source, phase, prob_source})' data/prewarm_pool/latest_pool.json`

## Check values

- T1 blk650: flagged 989 / 107 games, hit 85.6, mean p 79.0, r +6.7 (SE 3.9).
- T4 ALL × s1: 87 legs blocked on 3 days, r −2.1 (SE 5.1).
- T5 expected wins: none 4.00, blk650 1.94, g10 1.85, prot96 7.35.
- T7 walk-forward NE 85–90 pregame: n 1,411, ΔBrier −0.00022 (SE 0.00031).
