# CLA-914 addendum: programs run after the packaging pass

Run from the main thread at about 04:55 AM PT on 2026-12-30, after the desk-check in `README.md` flagged the open-to-close move slope. Both are inline `jq`; `S` is this folder (type the absolute path when pasting).

## P23 robust variants of the open-to-close move slope

Purpose: check whether the slope of DraftKings close minus open on crew z depends on a few large moves. Result: raw +0.445 (t 2.66, 403 games); winsorised at 8 points +0.334 (t 2.34); winsorised at 5 points +0.248 (t 1.94); without the 14 games that moved 8 or more +0.162 (t 1.22, 389 games); moves under 5 points +0.113 (t 1.00, 351 games). Line rose / fell: 30 / 30 under HIGH crews, 19 / 41 under LOW crews. Mean move by bucket: LOW -1.66, MID -0.51, HIGH -0.14. Final minus close on z without the big-move games: +0.62 (SE 0.86).

```
jq -s -c 'def co(x; y): (map(x)|add/length) as $mx | (map(y)|add/length) as $my | (map((x-$mx)*(x-$mx))|add) as $sxx | (map((y-$my)*(y-$my))|add) as $syy | (map((x-$mx)*(y-$my))|add) as $sxy | {n: length, b: ($sxy/$sxx*1000|round/1000), se: ((((($syy - $sxy*$sxy/$sxx)/(length-2))/$sxx)|sqrt)*1000|round/1000)} | . + {t: (.b/.se*100|round/100)}; def wz($c): if . > $c then $c elif (0 - $c) > . then (0 - $c) else . end; map(select(.has_post and .nmin >= 10 and .zw != null and .ouc != null and .ouo != null) | . + {mv: (.ouc - .ouo), rs: (.hs + .as - .ouc)}) | {raw: co(.zw; .mv), wins8: co(.zw; (.mv|wz(8))), wins5: co(.zw; (.mv|wz(5))), drop8: (map(select((.mv|fabs) < 8)) | co(.zw; .mv)), under5: (map(select((.mv|fabs) < 5)) | co(.zw; .mv)), sign_test: {up_hi: (map(select(.zw >= 1 and .mv > 0))|length), dn_hi: (map(select(.zw >= 1 and 0 > .mv))|length), up_lo: (map(select(-1 >= .zw and .mv > 0))|length), dn_lo: (map(select(-1 >= .zw and 0 > .mv))|length)}, mean_mv_by_bucket: {lo: (map(select(-1 >= .zw) | .mv) | add/length*100|round/100), mid: (map(select(.zw > -1 and 1 > .zw) | .mv) | add/length*100|round/100), hi: (map(select(.zw >= 1) | .mv) | add/length*100|round/100)}, big: (map(select((.mv|fabs) >= 8)) | map({d: .d[5:10], mv, z: (.zw*100|round/100)})), rs_drop8: (map(select((.mv|fabs) < 8)) | co(.zw; .rs))}' S/gz914.jsonl
```

## P24 persistence on the strictly unseen game block

Purpose: P7's `new_block` included the five Dec 25 games that earlier passes already had. Strict block = Nov 18-30, Dec 23, Dec 26. Result: unseen 92 games, slope +0.653 (SE 0.734, t 0.89, r 0.093); seen 313 games, +1.169 (SE 0.351, t 3.33, r 0.185). The report uses these.

```
jq -s -c 'def co(x; y): (map(x)|add/length) as $mx | (map(y)|add/length) as $my | (map((x-$mx)*(x-$mx))|add) as $sxx | (map((y-$my)*(y-$my))|add) as $syy | (map((x-$mx)*(y-$my))|add) as $sxy | {n: length, r: ($sxy/(($sxx*$syy)|sqrt)*1000|round/1000), b: ($sxy/$sxx*1000|round/1000), se: ((((($syy - $sxy*$sxy/$sxx)/(length-2))/$sxx)|sqrt)*1000|round/1000)} | . + {t: (.b/.se*100|round/100)}; map(select(.has_post and .nmin >= 10 and .zw != null)) | {strict_unseen: (map(select((.d >= "2026-11-18" and "2026-11-30" >= .d) or .d == "2026-12-23" or .d == "2026-12-26")) | co(.zw; .ew)), seen: (map(select(((.d >= "2026-11-18" and "2026-11-30" >= .d) or .d == "2026-12-23" or .d == "2026-12-26") | not)) | co(.zw; .ew))}' S/gz914.jsonl
```

## P25 crew fetch lead

Purpose: confirm pregame crews were known before the leg decision time (tip minus 30 minutes). Result: 89 crews, all fetched before tip, 88 at least 30 minutes before, median lead 361 minutes, shortest 28.

```
jq -s -c 'def tm: .[0:16] | strptime("%Y-%m-%dT%H:%M") | mktime; map(select(.fa != null and .tip != null and (.refs|length) >= 2) | ((.tip|tm) - (.fa|tm)) / 60) | {n: length, before_tip: (map(select(. > 0))|length), before_decision: (map(select(. >= 30))|length), median_lead_min: (sort | .[(length/2|floor)]), min_lead: min, max_lead: max}' S/pregame_nba.jsonl
```

## Ledger

Seven cells were added for these re-checks (five move variants, two persistence blocks); the pass total is 207. `multiple_testing_ledger.jsonl` carries a `post_deskcheck_robustness` line and a `TOTAL_REVISED` line.
