# CLA-752 scripts (cross-sport transfer of CLA-720 teammate-Out leg rules)

Every number in the report came from **inline jq** in this worker. `python3` is refused, and `shadow_752.py` was **not executed**. No SQLite database was opened. No result for a game on or after 2026-12-27 was read: `e645.jsonl` ends on Dec 26, extracts filter `d <= "2026-12-26"`, and NFL legs filter `slate_date <= "2026-12-26"`.

## Inputs (read-only)

| File | Use |
|---|---|
| `../CLA-645_scripts/e645.jsonl` | Tracker legs Dec 3–26 (NBA, NCAAB, NHL), with first and last quote `a0/b0`, `a1/b1` |
| `../CLA-556_scripts/nhl_dressed.jsonl` | 307 ESPN NHL boxes, with dressed keys (first initial + surname) |
| `../CLA-069_scripts/pbp_game_2027.jsonl`, `game_feats_2027.jsonl` | NCAAB player minutes per game, plus game date and team ids |
| `../CLA-690_scripts/placed690.json` | NBA placed legs, with teammate-Out relation at placement |
| `research/loss_autopsy/legs_all.jsonl` | NFL placed legs |
| `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | NFL weekly player usage (carries + targets) |

## Programs (shape; full one-liners as run)

1. **`nhl_abs.jsonl`.** Read `nhl_dressed.jsonl`, sort by `ko`, and reduce in order with a per-team history of key lists. Regulars are the keys present in every one of the last ≤ 5 prior games. `abs` is the regulars missing from this game.
2. **`ncaab_abs.jsonl`.** `cat game_feats pbp | jq -n 'reduce inputs …'` merges by game id. Watch the precedence: `with_entries(.value |= (map({key:.[0], value:.[2]}) | from_entries))`. Then sort by `dayn` and reduce in order. Regulars appear in ≥ 3 of the last 5 games, with mean minutes over those appearances ≥ 25. `abs` is the list of absent regulars' prior mpg.
3. **`ncaab_legs752.jsonl` and `nhl_legs752.jsonl`.** `cat abs.jsonl e645.jsonl | jq -n 'reduce inputs …'`, branching on `has("h")` or `has("tm")`.
   - NHL player match: strip the trailing digits from ticker segment 3. Then find the single team whose dressed key `k` is a suffix with a 2–4 character prefix left over (the team code).
   - Mid = (a1 + b1)/2. Clean = width ≤ 0.0501, bid ≥ 0.30, ask ≤ 0.99.
4. **`nfl_legs752.jsonl`.** `cat csv legs | jq -R -n`. Strip quoted fields with `gsub("\"[^\"]*\"";"")`, use header-indexed columns and REG rows only.
   - Weeks: ≤ Dec 7 = 13, ≤ 14 = 14, ≤ 21 = 15, else 16.
   - Team: the longest csv team code `k` with `($p|startswith($k)) and ($gk|contains($k))`, with `JAC→JAX`.
   - **Trap:** writing `select(($p|startswith(.)))` evaluates `.` as `$p`, which is always true. Bind `. as $k` first.
   - Another trap: `"" | split(":")[0]` is null. Guard it with `// ""`.
5. **Cells.** `def cell` gives n, games, hit, mid (or ask), residual, game-clustered SE with G/(G − 1), t and Brier.
6. **ρ.** `def rho` uses one leg per player (max mid or ask) and clusters = game + team with ≥ 2 players. ρ = Σ(S² − Σe²) / Σ((Σs)² − Σs²), with s = √(p(1 − p)).
7. **S752-1.**
   - Directional residual e = (y − m) × (+1 if NO, −1 if YES) on clean total legs at 85c+, classes none / small (< 30) / big (≥ 30 mpg).
   - Halves are split at Dec 15.
   - Walk-forward: mid + δ·dir, clipped to [0.5, 0.995], on the Dec 15–26 big-absence legs.

## Check values

- NHL NO ρ, all: 0.120 (156 clusters). This matches CLA-583's 0.12.
- NCAAB 85c+ clean panel: 7,714 legs, 701 games, hit 92.4, mid 92.4, Brier 0.06807.
- S752-1: 392 legs, 68 games, +4.7 pp, t 1.88. Second-half Brier 0.03963 → 0.03785 at δ 5c.
- NBA placed YES 85c+ ρ: flagged 0.037 (29 clusters), unflagged −0.044 (68 clusters).
