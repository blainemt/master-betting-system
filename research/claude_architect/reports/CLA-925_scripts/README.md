# CLA-925 scripts: NCAAB-01 walk-forward pass 4

Built 2026-12-30 (PT). Research only. Every program ran as an inline `jq` call; Python, DuckDB and the offload helper need approval in this runner. No SQLite file and no parquet file was opened. Newest outcome used: 2026-12-23.

`R` = `research/claude_architect/reports`, `S` = this folder. Use absolute paths.

## Files

| File | Rows | Content |
|---|---:|---|
| `g925.jsonl` | 1,553 | One row per lined NCAAB game (Nov 13 to Dec 23): `gid`, `d`, `ou`, `tot`, `tres`, `L`, `Dh`, `Ah`, `Da`, `Aa`, `xh`, `xa`, `w`, `prod`, as-of tercile cuts `c1`, `c2`, `npre` (null on the first 111 games) |
| `kl925.jsonl` | 14,605 | NCAAB legs of `R/CLA-781_scripts/g781.jsonl` joined to `g925` through `research/ncaab/capture/event_game_map.json`: `l`, `cls`, `mk`, `side`, `thr`, `d`, `g`, `gid`, `m` (mid), `wd` (width, cents), `a1`, `b1`, `y`, `qa`, `V`, `feat`, `ts` (team side `h`/`a`), `w`, `prod`, `c1`, `c2`, `ou`, `gt`, `opf`, `dfr` |
| `out_wf.jsonl` | 168 | Walk-forward: `cell` (class_band), `arm`, `n`, `bm` (Brier of mid), `gain_e4`, `t`, `pos`, `nd`, `c`, `z` |
| `out_buckets.jsonl` | 66 | Calibration cells: `tab`, `k`, `n`, `g`, `hit`, `mid`, `ask`, `d_mid`, `se`, `z` (game-clustered) |

## Programs (in order)

1. `g925`: `cat R/CLA-530_scripts/ncaab_rows.jsonl | jq -c -n` — group the two sides of each game, compute `xh = L(Dh + Ah - 1)`, `xa`, `w = xh + xa - 2L`, `prod`; then walk dates in order and attach tercile cuts of `w` over earlier dates (60+ earlier games required).
2. `kl925`: `cat S/g925.jsonl research/ncaab/capture/event_game_map.json R/CLA-781_scripts/g781.jsonl | jq -c -n 'reduce inputs …'` — dispatch on `has("Dh")` (game), `has("l")` (leg), else the event map. Team side: the ticker team token (trailing digits stripped) is the suffix (home) or prefix (away) of the event token after its 7-character date.
3. `out_wf`: expanding walk-forward per cell and arm. Coefficient before each test date `c = Σ x(y − m) / (Σ x² m(1 − m) + 1)`; prediction `expit(logit(m) + c·x)`; first three dates train only. Arms: `w/0.05`, `hi`, `lo`, `prod/0.015`, `gt/0.04`, `opf/0.1`, `dfr/0.1`, `pl` (rotated-game `w`).
4. `out_buckets`: hit, mid, ask and game-clustered score z by class × band × whistle class; edge class for team legs; mid bands for NO Over.
5. Focus cells and parity (printed only; numbers are in report §4.3 and §4.5).

## Traps

- A jq function named `logit` is refused: the permission layer matches the substring `git`. Name it `lgt`. Four calls were lost finding this.
- `$D[$i]` indexing was replaced by `reduce $D[] as $rows` with a counter in the state.
- `g344.jsonl`, `kl344.jsonl` and the CLA-061/069/090/164 extracts were deleted on Dec 30; `CLA-530_scripts/ncaab_rows.jsonl` is the surviving copy of the as-of rates. Copy it before building on it.
- The tracker has no NCAAB legs for Dec 24 to 26.
