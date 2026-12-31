# CLA-891 scripts (live and sharp-market pass on the CLA-720 / 752 / 791 teammate-Out and absence family)

Report: `../cla-891_live_and_sharp_market_integration_follow_through_on_report_c.md`.

Every number came from **inline jq** run by Worker 7 on 2026-12-30 (`python3` needs approval in this runner). `absence_live_891.py` mirrors the programs and was **not executed**; run `python3 -I <abs path>/absence_live_891.py --selftest` first. `absence_live_v1.jq` is the stage body exactly as pasted inline (`jq -f` is refused here). No SQLite file, `-wal`/`-shm`, protected app or network call was used.

**Holdout.** Game extracts filter `date < "2026-12-27T08:00"` before writing. NCAAB absences end Dec 23; stamped captures end Dec 15; NBA ends Dec 25. Pool files (Dec 26 19:19 – Dec 29 23:53 PT) were read for quotes and status stamps only, with fields selected explicitly (never print `watch_items`).

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-891_scripts`.

## Inputs (read-only)

| File | Use |
|---|---|
| `R/CLA-643_scripts/nc643.jsonl` | 7,246 NCAAB total legs: Kalshi mids at first / hold / last quote (`fm/hm/lm`, widths `fw/hw/lw`, `fh/hh` hours and `lmin` minutes to tip), rung `k`, DK open `to`, close `tc`, final `tot`, `bm` = close − open |
| `R/CLA-752_scripts/ncaab_abs.jsonl` | NCAAB absent regulars per game (`h.abs`, `a.abs` = prior mpg of each absent regular) |
| `R/CLA-791_scripts/nhl_legs791.jsonl` | NHL points legs × TOI-weighted own / opponent top absences |
| `R/CLA-645_scripts/e645.jsonl` | First and last tracker quote (`a0/b0/t0`, `a1/b1/t1`, `tip`) |
| `R/CLA-841_scripts/ncaab841.jsonl` | Placed NCAAB legs with game token and absence class |
| `data/_guardian_close_capture/ncaab/2026-12-*.jsonl` | Stamped DraftKings captures: `fetched_at`, `lead_min`, `total`, `open.total` (Dec 4–15, about 40 to 5 minutes before tip) |
| `data/raw/nba_v2/summary/*.json` | NBA box minutes, DK open / close total, final score (344 games to Dec 25) |
| `data/raw/nba_v2/injuries/` | File names only (snapshot cadence) |
| `data/prewarm_pool/pool_2026*.json`, `latest_pool.json` | Quotes, `injury_status`, `injury_fetched_at`, `sharp_age_min` |

## Outputs

| File | Rows | What |
|---|---:|---|
| `j891.jsonl` | 7,228 | `nc643` + `amax`, `na`, `np`, `cl` (big ≥ 30 mpg, small, none). 696 games: 72 big, 106 small, 518 none |
| `imp891.jsonl` | 696 | Per game: `iF/iH/iL` = Kalshi-ladder implied total at first / hold / last quote (null if the ladder does not bracket 0.5), `to`, `tc`, `tot`, `bm`, `cl` |
| `cap891.jsonl` | 393 | Per event: capture leads, `a30` = latest capture at least 30 minutes before tip, `last` = latest capture before tip, `op` = open total |
| `wf891.jsonl` | 2,781 | Walk-forward test legs: `f` (big and \|bm\| ≤ 1), `f2` (big and bm ≥ −1), offsets `o1/o2`, adjusted `p1/p2` |
| `nba_g891.jsonl` | 344 | NBA games: scores, `tc`, `to`, per-team players with minutes > 0 |
| `nba_abs891.jsonl` | 296 | NBA games with at least 3 prior games per team: `amax`, `asum`, `nabs`, `cl`, `bm`, `tot` |
| `nhl891.jsonl` | 1,451 | `nhl_legs791` + first-quote mid `fm`, widths, quote and tip times |
| `g891.jsonl` | 227 | Surviving NCAAB November game rows (summaries folder was pruned to 343 files); not used in any result |
| `shadow_cla891_pool_20261229_2353.jsonl` | 242 | Executed stage output, schema `cla891.absence_live.v1` |
| `absence_live_v1.jq` | — | Stage body as run |
| `multiple_testing_ledger.jsonl` | 12 rows / 142 looks | 0 promoted |
| `absence_live_891.py` | — | Prototype (not executed): `decide`, `walk_forward`, `score`, `implied_total`, self-test |

## Program shapes

1. **j891.** `cat ncaab_abs nc643 | jq -c -n 'reduce inputs …'`, dispatch on `has("h")`; `amax = max(h.abs + a.abs) // 0`.
2. **Cells.** `def cell(f)`: mean of `f`, game-clustered SE = sqrt(Σ_g (Σ(f − m))²)/n × sqrt(G/(G − 1)). Directional residual `(y − mid) × dir`, `dir` = +1 for NO, −1 for YES. Leg filters: mid ≥ 0.85 and width < 0.0501 at the quote being scored.
3. **Game level.** `group_by(.g) | map(.[0])`, then mean and simple SE of `tot − tc`, `tot − to`, `bm` by class and by bucket (`bm < −1.4` down, `> 1.4` up, else flat; no game has \|bm\| = 1.5).
4. **Walk-forward (`wf891`).** Dates sorted, 3 warm-up; offset = clamp(r·G/(G + 30), ±0.05) from flagged legs on earlier dates; p′ = clip(lm + off·dir, 0.5, 0.995). Scoring: Brier, log loss, paired clustered t on the Brier change.
5. **Implied total (`imp891`).** Per game and quote: P(over) per rung = mid for YES rows, 1 − mid for NO rows, averaged per `k`, clean rows only; first adjacent pair with p0 ≥ 0.5 > p1; total = k0 − 0.5 + (k1 − k0)(p0 − 0.5)/(p0 − p1).
6. **As-of walk-forward.** `cat imp891 j891 | jq -c -n`, dispatch on `has("nl")`; flag = big and \|iL − to\| < 1.4; same protocol as 4.
7. **Stamped captures.** `cat ncaab/2026-12-*.jsonl | jq -c -n '[inputs …] | group_by(.g)'`; join to `imp891` on the ESPN event id.
8. **NBA absences.** `jq -s 'sort_by(.date) | reduce …'` with a per-team list of the last 5 games; regular = in ≥ 3 of them with mean minutes ≥ 25; absent = regular with no minutes in this game.
9. **NHL quote path.** `cat nhl_legs791 e645 | jq -c -n`, dispatch on `has("tt")`; cells exclude `self`, require `10 > tt` and `10 > ot` (the NJ–OTT empty-box trap from CLA-841), clean widths at both ends and at least 3,600 s between quotes.
10. **Pool audit.** `cat pool_2026*.json | jq -c '{g, prot, stamped, ages, st}' | jq -s`; stamp age = build time − `injury_fetched_at`. `generated_pt` carries `-08:00`; `injury_fetched_at` is UTC.
11. **Stage.** `jq -c '<absence_live_v1.jq body>' latest_pool.json`.

## Traps

- `data/cbb/summaries/` now holds 343 files (2,757 on Dec 26) and `CLA-044_scripts/analysis_2027.jsonl`, `CLA-061_scripts/*.jsonl` and `CLA-069_scripts/*_2027.jsonl` are gone. `nc643.jsonl` is the surviving NCAAB table with DK open and close; copy it before building on it.
- The close-based flat flag is look-ahead. Any book-move feature must use a line stamped before the quote.
- Cells with one or two misses print tiny clustered SEs (the NO side of H891-1 shows t 6.28 on 1 miss in 83). Read them as counts.
- `ncaab841.jsonl` has null `y` on some rows; guard before subtracting.
- The pool's `sharp_age_min` is 0.0 on a fetching build and about 14 on others (CLA-883); the age at placement is (now − build time) + `sharp_age_min`. The latest build was a fetching build.
- Production `leg_policy_v2` already vetoes Out through Day-To-Day and requires `injury_fetched_at` within 6 hours for NBA props; its age loop breaks when the leg has no model p (lines 327–328, working tree at 3:27 AM PT Dec 30). Compare any new status rule against it before calling it new.
- jq: an `if … then {…} else (… {…}) end` branch needs the opening parenthesis after `else`, or the object's closing parenthesis is unmatched.
