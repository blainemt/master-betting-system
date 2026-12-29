# live_gauss_nba_tt_v1 — build report (PAPER ONLY)

Built and frozen **2026-12-23 6:21 AM PT** (`2026-12-23T14:21:48.828552Z`) following `research/live_game/PREREG_live_gauss_v1.md` (Dec 9 2026 design prereg) and `PREREG_NOTE.md` (committed `415c0301b` before fitting). Does **not** touch `clock_emp_v1` or anything under `research/live_game/`. Zero Kalshi prices or asks read; zero live legs graded.

## Training data & cutoff
- Source: `data/raw/nba_v2/summary/*.json` (ESPN 2026-27 NBA play-by-play, read-only).
- Cutoff: last play wallclock strictly before `2026-12-23T08:00:00Z` (last full PT day = **2026-12-22 PT**).
- Files: **342** total; **332** usable (**10** skipped for `pbp_final_mismatch`); **16,011** minute snapshots; **14 OT games** (13 1OT, 1 2OT); **2** neutral-site games.
- Game end range: `2026-10-20T21:36:16Z` to `2026-12-22T05:49:04Z`. Mean final: home `113.54`, away `112.31` (home win rate `51.20%`).

## Frozen parameters (`params.json`)
| Parameter | Full fit (332g, 16,011 snaps) | Dev-train fit (282g, 13,606 snaps) | Reg-only diag (15,936) | OT-only diag (75) |
|---|---:|---:|---:|---:|
| `r` (pts/team/s) | `0.03922266` | `0.03926730` | `0.03922287` | `0.03606061` |
| `home_offset` (pts/team/s) | `0.00014927` | `0.00017527` | `0.00014910` | `0.00270707` |
| `a` (pts²/team/s) | `0.05162374` | `0.05332663` | `0.05162331` | `0.05362067` |
| `rho` (residual corr) | `0.14072976` | `0.12434381` | `0.14091949` | `-0.16119132` |

Implied 48-min mean: `112.96` pts/team (`113.39` home / `112.53` away); implied 48-min team SD: `12.19` pts. Raw `corr(R_home, R_away)` diagnostic is `0.9432` (clock-driven, not used).

## Chronological dev holdout (DEV ONLY — NOT promotion evidence, NO Kalshi asks)
- Dev-train: 282 games (ending through `2026-12-17T02:24:11Z`); Holdout: **50 games** (`2026-12-17T02:24:17Z` to `2026-12-22T05:49:04Z`, 1 OT game).
- Evaluated across strikes `[100, 110, 115, 120, 130]`, both teams, every game-minute snapshot (**24,050** evals), using **dev-train-only** parameters (zero leakage).
- Pooled: **Brier `0.11689`** vs constant dev-train baseline `0.24607`; **log loss `0.36173`** vs `0.68528`.
- By quarter: Q1 Brier `0.15753` (LL `0.48001`), Q2 `0.13435` (`0.41271`), Q3 `0.11027` (`0.34125`), Q4 `0.06520` (`0.21193`), Q4 last 5m `0.05418` (`0.18101`).
- **Honest calibration flag (pre-existing v1 spec limitation):** holdout hit rate was `42.20%` vs `mean_p = 45.22%` (`+3.02 pp` high; home `+4.98 pp`, away `+1.06 pp`), largest in `20–60%` bins (`+6.1` to `+8.0 pp`). Q4 last 5m was `-0.16 pp`. Dec 17–22 scored slightly lower than Oct–mid-Dec, and the v1 Gaussian spec omits pregame team-strength/pace/opponent terms (same limitation documented for `live_gauss_ncaab_v1`). OT holdout has only 1 game (`n=50`).
- Unit tests: `test_model.py` **7/7 passed** (t=0 deterministic, tie→OT, NBA 4×720+300 clock, symmetry when h=0, monotonicity in line & score, rejects non-TEAMTOTAL/bad inputs, [0,1] bounds).

## Deviations / notes
1. Built under `research/codex_manager/builds/2026-12-23_live_gauss_nba_tt_v1/` (did not edit `research/live_game/`; see `HANDOFF.md`).
2. 47 games contained official ESPN score drops/corrections; kept identically to `live_gauss_ncaab_v1` (reading score after the last play at/before snapshot clock).
3. `home_offset` applies to listed home team even at the 2 neutral-site games.
4. `TEAMTOTAL` only; `live_p` raises `ValueError` for other markets. Remaining pending item from `PREREG_live_gauss_v1.md`: `live_pois_nhl_v1` (requires NHL summary fetch + primary-source verification of Kalshi OT/SO settlement rules before freezing).
