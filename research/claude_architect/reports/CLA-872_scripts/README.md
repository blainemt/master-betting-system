# CLA-872 scripts: live / sharp / news layer on the CLA-810 rule card

Everything here was produced with inline `jq` (python3 needs approval in this runner; `jq -f` and `--slurpfile` are refused, so programs are inline and inputs are concatenated with `cat` and dispatched on field names). Holdout: every input row has a game date `< 2026-12-27`; DraftKings lines stop at Dec 25 (ESPN summaries). No SQLite file was opened (including `odds_hist.db`), and nothing was sent over the network.

| File | Rows | What |
|---|---:|---|
| `j872.jsonl` | 9,298 | NBA tracker legs from `CLA-810_scripts/t810.jsonl`, joined by ESPN game id to DraftKings open/close spread and total (`CLA-869_scripts/g869.jsonl`, ESPN `pickcenter`) and by leg id to the CLA-868 horizon panel (`CLA-868_scripts/hz868.jsonl`: T−4.5 h quote, own-player injury label at T−4.5 h and last pre-tip). 7,075 legs (88 games) have lines. |
| `q7_placed_steam.jsonl` | 35 | Placed unique pregame NBA legs (`CLA-765_scripts/l765.jsonl`, earliest copy, ask 0.85–0.995) × DK move cells, by class |
| `multiple_testing_ledger.jsonl` | 12 | Cells logged by this pass |
| `cla872_live_leg_gate.py` | — | Prototype gate + shadow writer, **not executed**; `--selftest` has 12 hand-checked asserts |

## Field definitions in `j872.jsonl`

- `mva` = DK spread move **against the player's team**, close − open of that team's line (home: `spc − spo`; away: `spo − spc`). Team side: `tm` = A (first team of the Kalshi game code = away; verified on 401910087 CLECHI → CLE away, CHI home) or B (home).
- `dtot` = DK total close − open.
- `tsp` = team's closing spread; `mar` = final margin (diagnostic only, never a feature).
- `inj270`, `injlast` = own-player injury label at T−4.5 h and at the last pre-tip tracker quote.
- `m270` = tight (width ≤ 5c) T−4.5 h mid; hz868 `a`/`b` are already side-specific (checked on a NO leg: NO ask 0.82 = t810 m1 0.815).

## P1 join (one line)

```
cat CLA-869_scripts/g869.jsonl CLA-868_scripts/hz868.jsonl CLA-810_scripts/t810.jsonl | jq -n -c 'reduce inputs as $r ({G:{},H:{},T:[]}; if ($r|has("spc")) then .G[$r.g]=$r elif ($r|has("h")) then (if $r.s=="nba" then .H[$r.l]=(($r.h|map(select(.H==270))|.[0]) + {injlast:$r.injlast}) else . end) elif ($r.s=="nba" and $r.d<"2026-12-27") then .T+=[$r] else . end) | .G as $gl | .H as $hz | .T[] | . as $l | ($gl[.g] // null) as $g | ($hz[.l] // {}) as $h | (.tm=="B") as $home | {l,mk,side,g,d,fd,p,tm,m1,w1,y, gl:(...all four lines non-null...), mva:(if $home then ($g.spc-$g.spo) else ($g.spo-$g.spc) end), tsp:..., dtot:($g.toc-$g.too), mar:..., inj270:$h.inj, injlast:$h.injlast, m270:(if tight then (($h.a+$h.b)/2) else null end)}' > CLA-872_scripts/j872.jsonl
```

Check value: `{"n":9298,"gl":7075,"games":88,"inj":9298,"m270":6761,"maxd":"2026-12-25","mind":"2026-12-03"}`.
Team-game move distribution: spread against ≥ 2: 29, toward ≥ 2: 29, flat: 118 (of 176). Game totals: down ≥ 4: 15, down 2–4: 7, flat: 47, up 2–4: 10, up ≥ 4: 9 (of 88).

## Shared cell definition

```
def cell: {n:length, gm:(map(.g)|unique|length), hit, mid, res:((Σ(y−m1))/n×100), se:(sqrt(Σ_game (Σ(y−m1))²)/n×100)};
```

Walk-forward offset (same as CLA-810 N4): for date D, offset = mean(y − m1) over strictly earlier dates in the cell × n/(n+100); p = clamp(m1 + offset, 0.5, 0.995); first date dropped.

## Passes and check values

- **L1** steam passthrough, both sides × spread/total buckets, m1 0.85–0.99 (16 cells) + YES by market × spread (12 cells).
- **L2** T−4.5 h selection: residual vs `m270` and vs `m1`; mean drift `m1 − m270` (12 cells). Max |drift| 0.25c.
- **L3** team/game D in steam games (|mva| ≥ 2 or |dtot| ≥ 4) vs calm, one leg per player-date, m1 0.85–0.98 (12 cells).
- **L4** copy count `nt` × pre-bet signals in `CLA-765_scripts/contracts765.jsonl` (4 × 5 cells).
- **L5** own-injury label and label path (12 cells).
- **L6** S810-2 band (NO 0.96–0.98) split by steam, total, spread, drift, market (16 cells); band × total × side (24 cells); thresholds −2…−6 (5); folds and per-game (3 + 15 descriptive).
- **L7** walk-forward offsets, 2 lead cells + 5 controls (7 cells). S872-1 check: `{"oos_n":146,"gm":14,"dates":9,"dB":-17.4,"better_dates":8,"raw_res":-5.4}`.
- **L8** Dabble 16 replay (greedy by mid, 1 per player, ≤ 3 per game, top 3 slips per date, NBA only): 6 variants + F2–F3 pair (8 cells).
- **L9** placed classes × DK moves (`q7_placed_steam.jsonl`, 35 cells) + placed NO ceilings band × total (6 cells).
- **L10** S869-1 replication on population family floors (PTS/REB/AST YES): 9 cells.

Dabble greedy (inline):
```
def build(legs): reduce range(0;3) as $k ({rem:legs, slips:[]}; if (.rem|length) < 16 then . else (reduce .rem[] as $l ({s:[], pl:{}, gc:{}, rest:[]}; if (.s|length)<16 and (.pl[$l.p]|not) and ((.gc[$l.g]//0)<3) then .s+=[$l] | .pl[$l.p]=true | .gc[$l.g]=((.gc[$l.g]//0)+1) else .rest+=[$l] end)) as $r | if ($r.s|length)==16 then .slips+=[$r.s] | .rem=$r.rest else .rem=[] end end) | .slips;
```
Check value V0: `{"slips":27,"hits":15.44,"exp":15.46,"all16":15,"exp16":15.65,"ge15":24}`.

## Traps found

1. `hz868` quote fields are side-specific; do not flip them for NO legs.
2. ESPN `d` in `g869` is the UTC date (Dec 4 for a Dec 3 local game); join by game id only.
3. `contracts765` has rows with `y = null` (unsettled or void): filter before subtracting.
4. Placed NO ceilings are almost never 94c+ (18 legs with lines), so S872-1 cannot be replicated on the placed set.
5. DK `open` is the ESPN opener (time unknown, usually the day before). A live build must use the Odds API 5M feed's own first-seen consensus as `open`; the threshold has to be re-checked on that definition before any use.
