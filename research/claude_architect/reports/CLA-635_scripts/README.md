# CLA-635 scripts: live and sharp-market integration for "what can go into a Kalshi combo right now"

Run from `/workspace/master-betting`. Every pass is a read-only, one-line jq program over JSON/JSONL files. No SQLite, no network, no orders, no RFQs. `python3 -c` needed approval in this runner, so nothing here is Python.

Holdout: every graded row is on a game before Dec 27, 2026 (Pacific slate date from `tip - 8h`). The only Dec 28 file read (`data/prewarm_pool/latest_pool.json`) holds **quotes only**.

## Inputs reused

| File | From | Rows used |
|---|---|---|
| `reports/CLA-182_scripts/legs.jsonl` | CLA-182 (tracker legs with First / H = last quote at least 60 min before tip / Last pre-game quote) | 29,674 graded legs with bids on all three snapshots |
| `reports/CLA-182_scripts/placed_status.jsonl` | CLA-182 (placed legs with placement-to-tip minutes and tracker quote age) | 4,334 |
| `reports/CLA-588_scripts/fill_legs_raw.jsonl`, `fill_legs_y.jsonl` | CLA-588 (combo_fill legs Dec 23–26) | 3,277 / unique graded contracts |
| `data/prewarm_pool/latest_pool.json` (04:31 PT Dec 28), `pool_20261227T1650.json`, `pool_20261226T1919.json` | prewarm pool | quotes only |

## Outputs

| File | What |
|---|---|
| `st635.jsonl` | 29,674 graded tracker legs: `y` = side hit (`r == sd`), `fm/hm/lm` mids at F/H/L, widths `fw/hw/lw`, `fh`/`hh` hours to tip, `lmin` minutes to tip of last quote, `hl` minutes H→L, injury labels `fi/hi/li` |
| `p1_requote.json` | Final-hour move buckets (L − H): hit vs H mid and L mid, game-clustered z, Brier delta |
| `p1b_requote_pooled.json` | Same, pooled moved (\|L−H\| ≥ 2c) vs flat, Brier delta with game-clustered SE |
| `p2_steam_buckets.json` | Steam buckets (H − F, at least 2 h apart): hit vs F and H mids; `cont` = mean later move L − H |
| `p2b_wf_momentum.json` | Walk-forward steam-momentum offset `p = clip(hm + b·(hm − fm))`, `b` fit on strictly earlier dates with ridge 0.5 |
| `p3_injury_transition.json` | NBA legs (L mid ≥ 0.80) by ESPN-label transition F → L |
| `p4c_nba_horizon_class.json` | NBA placed legs by placement horizon (live / 0–180 / 180+) × eligibility class |
| `shadow_cla635_pool_20261228_0431.jsonl` | Shadow gate verdicts for all 171 legs of the Dec 28 04:31 PT pool |

## Programs (exact bodies as run)

Extract (`st635.jsonl`):

```
jq -c 'select(.r=="yes" or .r=="no") | select(.F.b != null and .H.b != null and .L.b != null and .F.a != null and .H.a != null and .L.a != null and .F.b > 0 and .H.b > 0 and .L.b > 0) | {l, s, m, sd, g, tip, d:((.tip-28800)|todate|.[0:10]), y:(if .r == .sd then 1 else 0 end), fm:((.F.a+.F.b)/2), hm:((.H.a+.H.b)/2), lm:((.L.a+.L.b)/2), fw:(.F.a-.F.b), hw:(.H.a-.H.b), lw:(.L.a-.L.b), fh:((.tip-.F.t)/3600), hh:((.tip-.H.t)/3600), lmin:((.tip-.L.t)/60), hl:((.L.t-.H.t)/60), ha:.H.a, la:.L.a, fi:.F.inj, hi:.H.inj, li:.L.inj, nq} | select(.d < "2026-12-27")' reports/CLA-182_scripts/legs.jsonl
```

Trap: `r` in `legs.jsonl` is the **market** result (`yes`/`no`), and `a`/`b` are **side** quotes. The leg hit is `r == sd`. A first pass that used `r == "yes"` gave a 0.40 hit rate against 0.82 mids.

P1 (`p1_requote.json`):

```
jq -s -c 'map(select(.hl >= 30 and .hm >= 0.85 and .hw < 0.0501 and .lw < 0.0501)) | map(. + {dv:(.lm - .hm)}) | map(. + {bk:(if .dv <= -0.05 then "a_dn5+" elif .dv <= -0.02 then "b_dn2-5" elif .dv < 0.02 then "c_flat" elif .dv < 0.05 then "d_up2-5" else "e_up5+" end)}) | group_by([.s,.bk]) | map(. as $R | {s:.[0].s, bk:.[0].bk, n:length, g:(map(.g)|unique|length), hit:((map(.y)|add/length*1000|round)/1000), hm:((map(.hm)|add/length*1000|round)/1000), lm:((map(.lm)|add/length*1000|round)/1000), zh:((($R|map(.y-.hm)|add) / ([$R|group_by(.g)[]|(map(.y-.hm)|add|pow(.;2))]|add|sqrt) *100|round)/100), zl:((($R|map(.y-.lm)|add) / ([$R|group_by(.g)[]|(map(.y-.lm)|add|pow(.;2))]|add|sqrt) *100|round)/100), dB:((($R|map(pow(.y-.lm;2)-pow(.y-.hm;2))|add/length)*100000|round)/100000)})' st635.jsonl
```

P1b (`p1b_requote_pooled.json`):

```
jq -s -c 'map(select(.hl >= 30 and .hm >= 0.85 and .hw < 0.0501 and .lw < 0.0501)) | map(. + {mvd:(((.lm - .hm)|fabs) >= 0.02)}) | group_by([.s,.mvd]) | map(. as $R | ($R|map(pow(.y-.lm;2)-pow(.y-.hm;2))|add/length) as $m | {s:.[0].s, moved:.[0].mvd, n:length, g:(map(.g)|unique|length), hit:(map(.y)|add/length), hm:(map(.hm)|add/length), lm:(map(.lm)|add/length), bh:(map(pow(.y-.hm;2))|add/length), bl:(map(pow(.y-.lm;2))|add/length), dB:$m, se:(([$R|group_by(.g)[]|(map(pow(.y-.lm;2)-pow(.y-.hm;2)-$m)|add|pow(.;2))]|add|sqrt)/($R|length))})' st635.jsonl
```

P2 (`p2_steam_buckets.json`): as P1 with filter `(.fh - .hh) >= 2 and .hm >= 0.85 and .hw < 0.0501 and .fw < 0.0501`, bucket on `sv = hm - fm`, z against `hm` and `fm`, `cont = mean(lm - hm)`.

P2b (`p2b_wf_momentum.json`):

```
jq -s -c 'map(select((.fh - .hh) >= 2 and .hm >= 0.85 and .hw < 0.0501 and .fw < 0.0501)) | map(. + {sv:(.hm - .fm)}) | group_by(.s) | map(. as $S | (group_by(.d)) as $D | (reduce range(0;$D|length) as $i ({sxy:0,sxx:0,out:[]}; (.sxy/(.sxx+0.5)) as $b | .out += [$D[$i][] | {g, d, y, hm, sv, p:([([(.hm + $b*.sv), 0.995]|min), 0.01]|max), b:$b}] | .sxy += ($D[$i]|map(.sv*(.y-.hm))|add) | .sxx += ($D[$i]|map(.sv*.sv)|add))) | .out | map(select(.d > "2026-12-05")) as $O | ($O|map(pow(.y-.p;2)-pow(.y-.hm;2))|add/length) as $m | {s:$S[0].s, n:($O|length), g:($O|map(.g)|unique|length), b_final:($O|last|.b), b_min:($O|map(.b)|min), b_max:($O|map(.b)|max), bm:($O|map(pow(.y-.hm;2))|add/length), bp:($O|map(pow(.y-.p;2))|add/length), dB:$m, se:(([$O|group_by(.g)[]|(map(pow(.y-.p;2)-pow(.y-.hm;2)-$m)|add|pow(.;2))]|add|sqrt)/($O|length))})' st635.jsonl
```

P3 (`p3_injury_transition.json`): NBA, `lm >= 0.80`, transition class from `fi`/`li` (never listed / listed same / newly listed / cleared / status change), grouped by class × side.

P4c (`p4c_nba_horizon_class.json`): `placed_status.jsonl`, NBA, `hz_m` bands (< 0 live, 0–180, 180+), class `prot96+` / `prot<96` / `no` / `yes_other`; date-clustered z against the ask.

P5 (inline in report §5): `fill_legs_raw.jsonl` compliance counts (YES prop not `*PROT`, NO on YES-only series, NCAAB, non-core, max legs per game per ticket, `pp` flag by slate date); `fill_legs_y.jsonl` unique contracts by class × ask ≥ 96¢, game-clustered z against the ask.

Shadow gate (`shadow_cla635_pool_20261228_0431.jsonl`): the full stage body is in report §7.2. Summary pass:

```
jq -s -c '{n:length, verdict:(group_by(.verdict)|map([.[0].verdict,length])), blocks:([.[].block[]]|group_by(.)|map([.[0],length])), flags:([.[].flag[]]|group_by(.)|map([.[0],length])), secure_games:(map(select(.verdict=="ELIGIBLE_SECURE"))|map(.game_key)|unique|length)}' shadow_cla635_pool_20261228_0431.jsonl
```

## Check values

- `st635.jsonl`: NBA 13,299, NCAAB 14,313, NHL 2,062 legs.
- P2b walk-forward Brier delta (offset − mid): NBA +0.0000039 (SE 0.0000364, n 2,965); NCAAB −0.0000321 (SE 0.0000378, n 803); NHL −0.0000313 (SE 0.0000170, n 300).
- Shadow: 171 legs → BLOCK 122, ELIGIBLE 14, ELIGIBLE_SECURE 35 (14 games).

## Runner notes

- `["NBA",...] | index(.sport)` fails with "Cannot index array with string": bind `.sport as $sp` first.
- `sharp_age_min` in every pool snapshot is one value per file (0.0 at 04:31 Dec 28 and 19:19 Dec 26, 9.8 at 16:50 Dec 27): it is the cache file's mtime age (`prewarm_pool.py:598`), not the book's `last_update`.
