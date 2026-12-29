# CLA-789 scripts: walk-forward validation of CLA-749 leg rules

Every number came from inline `jq` run on Dec 28, 2026, 11:02–11:15 PT. Python was not used. No SQLite DB was opened, and no result for a game on or after Dec 27, 2026 was read: `x789` filters `gd <= 2026-12-26`, and the tl3 passes filter the same. Use absolute paths with no `cd`. Inputs are relative to `research/claude_architect/reports/`.

## Files

| File | Built from | Fields |
|---|---|---|
| `x789.jsonl` | `CLA-749_scripts/u749.jsonl` (legs with an ask, 5 sports, gd ≤ Dec 26) | gd, wk, sp, g, id, stat, sd, prot, pl, side, a, y, bucket, b90, npl, stacked, k7_keep, nested, mixed, k14_keep, dupser, k9_rank, k9_n, k9_keep, middle |
| `w1_rule_bucket_wf.jsonl` | x789, test wk ≥ 5 | r, b, flagged{n,hit,ask,d,se}, kept{…}, diff_pp, diff_se, wf_dBrier, wf_se |
| `w2_fold_and_askbin.jsonl` | x789 | r, by_wk[{wk,nf,nk,diff}], strat[{ab,nf,df,nk,dk}] |
| `w6_sequential_filter_wf.jsonl` | x789, wk 4–11 | r, weeks[{w,tr,te}], applied_weeks, applied_pos, applied_mean_te, sign_agree |
| `w3_tracker_safest.json` | `CLA-781_scripts/g781.jsonl`, NBA props, mid ≥ 0.85 | strat (class × mid band, safest vs other), dates, wf (offset ΔBrier) |
| `prot789.jsonl` | `CLA-461_scripts/tl3.jsonl`, *PROT YES, hit/miss, gd ≤ Dec 26, grouped by mt | mt, gd, g, sp, a (mean), w (mean width, $), y, ntk |
| `w4_ticket_violation.json` | tl3, Nov 9–Dec 26, tickets ≥ 4 legs, every ask known | groups by violation share: n, legs, O, E, OE, wins, pind |
| `w4b_ticket_oe_strata.json` | same | clean vs violating excess misses per leg, by leg count and week |
| `w5_v2_ruleset_calibration.json` | x789, test wk ≥ 5 | k7_by_sport, middle_by_sport, v2_rel (ask band), v2_bucket90, v2_all90 |

## Core programs

**x789 build** (one line in the session; split here only for reading):

```
jq -s -c '("2026-10-05"|strptime("%Y-%m-%d")|mktime) as $ref
 | [.[]|select(.a!=null and (.sp|IN("nba","nfl","nhl","ncaab","ncaaf")) and .gd <= "2026-12-26")] as $L
 | ($L|map(select(.pl!=null))|group_by([.g,.pl])|map(. as $G|(sort_by([(0 - .a), .mt])|.[0]) as $t
     |{k:($G[0].g+"|"+$G[0].pl), n:($G|length), top:($t.mt+":"+$t.sd), mixed:(($G|map(.sd)|unique|length)>1)})
     |reduce .[] as $x ({}; .[$x.k]=$x)) as $P
 | ($L|map(select(.pl!=null))|group_by([.g,.pl,.stat])|map({k:(.[0].g+"|"+.[0].pl+"|"+.[0].stat), n:length})|reduce .[] as $x ({}; .[$x.k]=$x.n)) as $N
 | ($L|map(select(.pl==null))|group_by([.g,.stat])|map(. as $G|(sort_by([(0 - .a), .mt])|.[0]) as $t|{k:($G[0].g+"|"+$G[0].stat), n:($G|length), top:($t.mt+":"+$t.sd)})|reduce .[] as $x ({}; .[$x.k]=$x)) as $S
 | ($L|map(select(.sp=="nhl" and .sd=="no" and .pl!=null and (.stat=="KXNHLPTS" or .stat=="KXNHLAST")))|group_by([.g,.side])
     |map(. as $G|sort_by([(0 - .a), .mt])|to_entries|map({k:(.value.mt+":"+.value.sd), r:(.key+1), n:($G|length)}))|add|reduce .[] as $x ({}; .[$x.k]=$x)) as $T
 | ($L|map(select(.pl==null))|group_by(.g)|map(. as $G|{g:$G[0].g,
     sn:($G|any((.stat|test("SPREAD")) and (.stat|test("1H")|not) and .sd=="no")),
     ty:($G|any((.stat|test("TOTAL")) and (.stat|test("TEAM|1H")|not) and .sd=="yes"))})|map(select(.sn and .ty))|map({(.g):true})|add // {}) as $M
 | $L[] | … emit row with bucket, b90, stacked, k7_keep (= $P top), nested ($N > 1), mixed, k14_keep (= $S top),
          k9_keep (rank ≤ 3), middle (game in $M and the leg is the full-game spread NO or total YES)'
```

**w1** defines `stats` (n, hit, ask, d, game-clustered se), `flag($r)`, `elig($r)` and `inb($b)`. It loops over rules × buckets and keeps cells with ≥ 15 flagged test legs. The walk-forward offset for test week w is δ = mean(y − a) over flagged training legs with wk < w (0 if < 30). Then p = clip(a + δ), and dB = (p − y)² − (a − y)², with a game-clustered SE.

**w6** sets dd(rows; r) = mean(y − a | kept) − mean(y − a | flagged), each with ≥ 10 legs. For each week w in 4–11, `tr = dd(wk < w)` and `te = dd(wk == w)`, and the rule is applied when tr > 0.

**w3** defines safest as the max-mid leg per (g, player token 3) over all tracker prop legs. Strata are cls × mid band. The walk-forward on dates [5:] fits δ for non-safest YES floors from prior dates (≥ 50 legs).

**w4/w4b** work per ticket:
- k7x = Σ(count − 1) over (game, player) groups;
- k14x = Σ(count − 1) over (game, series) groups of non-player legs;
- O = misses; E = Σ(1 − a);
- excess = Σ(O − E) / Σ legs, with SE from the ticket-level variance of O − E divided by Σ legs.

## Look count (multiple-testing ledger)

About 260 cells were inspected:
- w1: 29 cells × 2 (gap, ΔBrier);
- w2: 5 rules × (7 folds + 5 bands);
- w6: 5 sequential runs;
- w3: 16 strata, 15 dates, 1 walk-forward;
- *PROT: 18 cells plus 2 summaries;
- tickets: 3 + 6 + 14;
- tail-total: about 20;
- v2 set: about 20;
- Dabble: 7.

Holm's first step needs |z| > ~3.8. Only the tail-total K14 offset ΔBrier (t 4.1, harmful) clears it.
