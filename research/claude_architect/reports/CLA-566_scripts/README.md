# CLA-566 scripts — cross-sport transfer of reverse-engineered top-trader rules

All passes were run on Dec 28, 2026 (about 2:25–2:40 AM PT) as single-line `jq` programs from the repo root. Python and DuckDB need approval in the parallel runner, so `cla566_top_trader_xsport_shadow.py` has never been executed; run `--selftest` first (golden: Poisson P(2+) from P(1+) = 0.55 is 0.19067). No SQLite DB and no result dated Dec 27+ was opened. `R` = `research/claude_architect/reports`.

Shared helper (game-clustered mean of hit − anchor):

```
def r4: (.*10000|round/10000); def cs(f): length as $n | if $n == 0 then {n:0} else (map(.y - f)|add/$n) as $m | (group_by(.g)|map((map(.y - f - $m)|add)|.*.)|add|sqrt/$n) as $se | {n:$n, ng:(map(.g)|unique|length), hit:(map(.y)|add/$n|r4), p:(map(f)|add/$n|r4), gap:($m|r4), z:(if $se > 0 then ($m/$se*100|round/100) else null end)} end;
```

`bd(f)` = game-clustered Brier difference of anchor f minus mid (same as `CLA-555_scripts/README.md`).

| Output | Input | Program summary | Check value |
|---|---|---|---|
| `nhl_book_legs.jsonl` | `cat R/CLA-284_scripts/book_props_nhl.jsonl R/CLA-185_scripts/featx.jsonl \| jq -n -c` | reduce: open points rows → power-devig median per book row, keyed `date|initial+surname|n` (and `initial+all-but-first` names); player-collision map. NHL featx legs: code = ticker part 3 with digits removed, try `[2:]`,`[3:]`,`[4:]`; drop keys with 2+ players; direct rung or Poisson from n = 1 (`((0 - $lam)|exp)`); `asof = snap <= tip - hz*3600` | 349 rows; 347 tight; 312 Poisson; all as-of |
| `t4_nhl_book_gap_summary.json` | `nhl_book_legs.jsonl` | tight (`.b != null`, a − b ≤ 0.05): `cs(.mid)`, `cs(.pb)`, `bd(.pb)`, fire3 (pb − a ≥ 0.03), under3, mid ≥ 0.8 subset | bd +0.00011 z 0.14; fire3 n 2 |
| `t1_band_by_sport_tracker.jsonl` | `cat R/CLA-174_scripts/panel_ft.jsonl R/CLA-174_scripts/panel_dec26.jsonl \| jq -s -c` | tight; mid = (a+b)/2; group by [sp, band(ask)]: `cs(.mid)`, `cs(.a)`, taker ROI y/a − 1 − 0.07(1 − a), windows A ≤ Dec 14 / B | NBA 50–70: n 810, gap +0.0081, z 0.46 |
| `t2_band_side_by_sport_combo.json` | `R/CLA-057_scripts/dataset_a_dedup.jsonl` | ask in (0,1); g = ticker part 2; bands by [sport, band] vs ask; side table at ask ≥ 0.85 | NFL 70–85: n 338, gap −0.0472 |
| `t3_book_band_mlb_ncaaf_ncaab.jsonl` | `cat R/CLA-558_scripts/oc_mlb.jsonl oc_ncaaf.jsonl oc_ncaab.jsonl \| jq -s -c` | home (or favourite for NCAAB `pf_o`) rows mirrored to both sides; g = date; bands by open prob; vs open and close; halves | NCAAF 60–70: n 74, +0.1262, z 3.21 |
| `t7_book_band_wf.jsonl` | same | favourite side only; expanding band offset Σ(y − po)/(n + 50) on earlier dates (first 5 dates train, 60 for MLB); date-clustered ΔBrier | MLB +0.00023 z 2.51; NCAAF −0.0016 z −1.24 |
| `t5_maker_fill_by_sport.jsonl` | `R/CLA-185_scripts/featx.jsonl` | fa 0.90–0.99; fb = 2·fmid − fa; fa − fb ≤ 0.05; r = fb + 0.01; fill = amin ≤ r < fa; by [s, c] | NBA ceil: n 2,674, fill 29.9%, filled vs fa −0.0263 z −2.63 |
| `t6_longshot_mirror_by_sport.jsonl` | panel_ft + panel_dec26 | tight, mid ≥ 0.70; longshot win = 1 − y; bands by mid (≥ 0.93, ≥ 0.85, else); maker ROI y/b − 1, taker ROI after fee | NBA NO ls_7_15c: n 3,290, gap +0.0077 |

Traps: jq `exp` is arity 0; NHL featx rows can have null bid; `dataset_a` uses `cbb`/`cfb`; book rows are mirrored, so band cells are not independent pairs except at 50c.
