# CLA-765 scripts: live and sharp-market integration of the CLA-738 failure modes

Claude Architect worker 8, 2026-12-28, 09:40 to about 10:20 AM PT. Supports `../cla-765_live_and_sharp_market_integration_follow_through_on_report_c.md`.

- No SQLite database, `-wal`/`-shm` file, network call, order or RFQ. No production file edited. Outcomes only from placed legs on games Dec 3–26 (`CLA-650_scripts/j650.jsonl`); the Dec 26–28 pool shadow (`CLA-708_scripts/shadow_v3_pools.jsonl`) was read for supply metadata only.
- Every number came from an inline one-line `jq` program (absolute paths, no `cd`). `cla765_live_wave_gate.py` was **not executed**; its `__main__` holds two assertions.
- `R` = `/workspace/master-betting/research/claude_architect/reports`.

| File | Rows | What |
|---|---:|---|
| `contracts765.jsonl` | 5,487 (4,644 with both prices) | one row per slate × contract: distinct tickets `nt`, placements `np`, minutes between first and last placement `span`, first/last placer mid `pf`/`pl`, first/last lead, tracker steam, ticket list |
| `l765.jsonl` | 10,953 | j650 placed legs + CLA-708 news fields (`tmN`, `tmK`, `tmA`) + flags `rw1` (re-placed after a ≥2¢ rise), `dp`, `r96`, `g708`, `nk`/`nkap`/`nkall` (news public but not yet in our snapshot), `live020`, stat `st`, placement epoch `T` |
| `stage_wave_v2.jq` | 1 line | `cla765.wave_audit.v2` stage (paste inline with `jq -s -c '<body>' R/CLA-765_scripts/l765.jsonl`) |
| `wave_audit_v2_hist.jsonl` | 277 | v2 audit rows for every historical ticket |
| `multiple_testing_ledger.jsonl` | 11 | 176 looks; 400 cumulative |
| `cla765_live_wave_gate.py` | – | unexecuted stdlib port: `live_leg_checks`, `wave_audit_v2`, `unstack_w3` |

## Build programs (as run)

`contracts765.jsonl`:
```
jq -s -c 'def tz: ...; def tsu: ...; map(select((.ts // "")|length > 18) | . + {T:(.ts|tsu), tzok:((.ts|length) > 19)}) | group_by(.d+"|"+.tk) | map(. as $g | ($g|map(.ticket)|unique|length) as $nt | ($g|min_by(.T)) as $f | ($g|max_by(.T)) as $l | ([$g[]|select(.mnow!=null and .m60!=null)|(.mnow-.m60)]) as $st | {d:$f.d, tk:$f.tk, sd:$f.sd, cls:$f.cls, sport:$f.sport, game:$f.game, y:$f.y, nt:$nt, np:($g|length), span:((($l.T-$f.T)/60)|round), pf:$f.p2, pl:$l.p2, af:$f.a, al:$l.a, leadf:$f.lead, leadl:$l.lead, mnf:$f.mnow, mnl:$l.mnow, agel:$l.age, stmin:(...), stl:(...), lm:$f.lm, lw:$f.lw, qcf:$f.qc, qcl:$l.qc, tzok:$f.tzok, tickets:($g|map(.ticket)|unique)})|.[]' R/CLA-650_scripts/j650.jsonl
```
(`tz`/`tsu` as in `CLA-708_scripts/README.md` §1.) Legs with no placement timestamp (most Dec 26 rows) are excluded, which is why this file has fewer slate-contracts than `l765`.

`l765.jsonl`: `cat R/CLA-708_scripts/j708n.jsonl R/CLA-650_scripts/j650.jsonl | jq -n -c 'reduce inputs as $r ({N:{},L:[]}; if ($r|has("tmK")) then .N[$r.ticket+"|"+$r.tk] = $r else .L += [$r] end) | ...'`. **Trap hit and fixed:** the first build used `($n.tmK // null)`, which turns `false` into `null` (jq `//` treats false as missing) and silently emptied every news-in-flight flag. The saved file uses `$n.tmK` directly.

## Analysis passes (report section → filter)

- §2 wave span / price move: `contracts765`, `pf`/`pl` not null, buckets `nt` 1 / 2 / 3–5 / 6+; rose = `pl − pf > 0.0199`, fell = `< −0.0199`.
- §2 walk-forward: prior-date offset Σ(y − pl)/(n + 50), clip 0.01–0.995, game-clustered ΔBrier; NCAAB excluded.
- §2 price memory: Brier(y, pl) − Brier(y, min(pl, pf)), no fitted parameter.
- §3 steam × class: `j650`, contract-first (`group_by(.d+"|"+.tk) | map(.[0])`), steam = `mnow − m60` at ±0.03.
- §4 lead × class: same, lead buckets >180 / 60–180 / 20–60 / 0–20 / live 0–20 / live >20.
- §5 news: `j708n`, PROT 85–97¢, `group_by(.tk) | map(min_by(.T))`, split by `tmK`, stat from series.
- §6 same-player: YES props, contract-first per slate, safest rung per series, player-games with ≥2 series; expected P(≥2 misses) by Poisson-binomial on `p2 − c`, c = mean(p2 − y) = 0.029.
- §7 supply: `grep -F '"delay_min":0,' shadow | grep -F PROT_FLOOR_YES | jq -s`, mid 0.96–0.99, by `minutes_to_start`.
- §8 ticket counterfactual: placebo ∏_{i<M}(k−i)/(n−i) per ticket, as in CLA-738.

## Check values

- l765: 10,953 legs, 277 tickets; `nkall` 382 placements on 63 tickets; `rw1` 172 placements on 67 tickets.
- R96 ticket rescue reproduces CLA-738: 32 vs placebo 15.4; G708 ∪ R96 60 vs 41.6.
- News contract cell reproduces CLA-708/738: 135 contracts, −3.9 (SE 2.7).
- Wave audit v2: REBUILD_R96 104, DIVERSIFY_W1E 113, UNSTACK_W3 11, OK 49.
