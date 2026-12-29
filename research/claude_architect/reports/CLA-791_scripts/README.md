# CLA-791 scripts (walk-forward pass 3 on CLA-752 / CLA-720 teammate-Out leg rules)

Every number in the report came from **inline jq** run by Worker 7 on 2026-12-28. `python3` needed approval in this runner, so `wf_791.py` was **not executed**. No SQLite database was opened. Every extract filters game date ≤ 2026-12-26.

## Inputs (read-only)

| File | Use |
|---|---|
| `data/raw/nhl_box/*.json` (NHL API boxscores, 2026020119–618) | Skater TOI, position, points per team-game. Filtered `gameDate <= "2026-12-26"` (493 games, Oct 16–Dec 26) |
| `../CLA-752_scripts/nhl_legs752.jsonl` | NHL points tracker legs with clean last mid |
| `../CLA-752_scripts/ncaab_legs752.jsonl` | NCAAB tracker legs with absence fields: `na` = absent regulars in game, `nh`/`nav` = home/away count, `amax` = largest absent regular's prior mpg |
| `../CLA-752_scripts/nhl_abs.jsonl` | ESPN id ↔ (puck-drop time, team) map, for the DK join |
| `data/_guardian_close_capture/nhl/*.jsonl` | DraftKings total line, last capture before puck drop (Dec 4–15) |

## Outputs

| File | Rows | What |
|---|---:|---|
| `nhl_tg.jsonl` | 986 | Team-game skater lists: key = team + first initial + surname letters (matches tracker `pk`), pos F/D, TOI seconds, points |
| `nhl_abs791.jsonl` | 986 | Regulars (in ≥ 3 of last 5 prior team games), top flag (top-6 F / top-4 D by prior mean TOI), absent regulars |
| `nhl_legs791.jsonl` | 1,451 | NHL points legs × own (`tt` top absent, `ta` any, `ttoi` absent TOI min, `self`) and opponent (`ot`, `otoi`) |
| `wf_nhl791.jsonl` | 403 | Walk-forward test legs (NO 85c+), offsets `o1/o2/o3` estimated on earlier dates, adjusted `p1/p2/p3` |
| `wf_s752.jsonl` | 2,852 | NCAAB total 85c+ walk-forward test legs: in-fold threshold `th`, offsets `del` (A) and `delf` (B), `p1`, `p2` |
| `nhl_tot791.jsonl` | 41 | NHL games with DK close total and combined top absences |
| `multiple_testing_ledger.jsonl` | 10 rows / 48 looks | 0 promoted |
| `wf_791.py` | — | Prototype mirror of the jq programs (not executed) |

## Program shapes

1. **nhl_tg.** `cat nhl_box/*.json | jq -c 'select(.gameDate <= "2026-12-26") | … forwards[] + defense[] → {k,pos,toi,pts}'`. TOI "mm:ss" → seconds.
2. **nhl_abs791.** `jq -s 'sort_by(.ko) | reduce …'` with a per-team list of the last 5 team-games. Group prior skaters by key, keep n ≥ 3, take top-6 F and top-4 D by mean TOI, absent = regulars not in this game. Rows with < 3 prior games get `abs: []`.
3. **nhl_legs791.** `cat abs791 legs752 | jq -n 'reduce inputs …'` keyed `d|t`, then the opponent row keyed `d|opp`. Legs where the player himself is absent (`self`, 11) are excluded from all cells.
4. **Walk-forward.** For each tracker date D after the first 3: estimate the flagged-cell residual on legs with d < D, cluster by game, offset = r·G/(G + 30) capped at ±5c, apply to flagged legs on D, clip to [0.50, 0.995]. NCAAB variant A also picks the mpg threshold from {25, 27.5, 30, 32.5, 35} with the highest prior t (≥ 10 games, t ≥ 1, tilt ≥ 0); variant B freezes T = 30.
5. **Scoring.** Brier and log loss vs the clean mid; paired Brier difference with game-clustered SE, G/(G − 1).

## Traps

- `nhl_box` holds Dec 27 games (2026020618 and others). Filter on `gameDate` before anything else.
- A cluster SE with one game divides by zero (`G/(G − 1)`); guard `g < 2`.
- jq `x >= null` is true for any number. Guard a null in-fold threshold before comparing.
- All-hit cells (e.g. NHL 95c+) give SE ≈ 0 and absurd t; read them as n only.
