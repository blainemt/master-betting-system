# Prereg addendum A3 — raw-snapshot backfill & schema mapping for quant_eq_r2 (frozen 2026-12-23 ~03:20 AM PT, pre-look)

Written by Codex Manager (Grok work), paper-only. **No outcomes, settlements, `expiration_value`, hit rates, Brier, log loss, or ROI have been read.** Only raw public-ask schema fields and snapshot counts were inspected.

## 1. Non-destructive raw-snapshot backfill (`archive_backfill/`)
- From Dec 18 12:33 PT through Dec 21, `asof_archiver.py` threw `JSONDecodeError` on 7 truncated lines in `data/2026-12-18..21.jsonl` (Dec 18: 2, Dec 19: 3, Dec 20: 1, Dec 21: 1; Dec 22–23: 0 bad lines).
- Frozen `asof_archiver.py` (verified SHA256 OK) and raw `data/*.jsonl` are **NOT modified**.
- `backfill_archive_from_raw.py` verifies `asof_archiver.sha256`, skips malformed JSON lines (logged by file & line number in `backfill_manifest.json`), groups intact snapshots strictly by their original pre-tip `captured_at`, calls the exact frozen `qeq_r2_incumbent_v0` functions from `asof_archiver.py` (`3 <= mins <= 90`, `tip PT date >= 2026-12-12`), skips any `(contract_id, side, decision_at)` already in `archive/<date>.jsonl`, and writes ONLY to `archive_backfill/<date>.jsonl` tagged `"backfilled_from_raw": true`.
- At the 30-date gate, report both `archive/`-only and combined `archive/ + archive_backfill/` results.

## 2. Schema gaps between `asof_archiver.py` and frozen `score_forward.py`
Inspected on archived fields only (no outcomes):
- **`main_threshold` half-integer check**: `asof_archiver.py:main_line()` returns a linearly interpolated float (on `archive/*.jsonl`: 1,192 half-integer vs 12,880 non-half-integer), whereas `score_forward.py` requires half-integers (`alt_threshold`: 14,072/14,072 half-integer). For the `score_forward.py` `main_threshold` field, round to the nearest half-integer: `floor(main_line) + 0.5` (equivalently `round(main - 0.5) + 0.5`; note `floor(x) + 0.5` maps `[k, k+1)` cleanly to `k + 0.5` without banker's-rounding ambiguity). Keep the raw float in `main_team_total_raw` for audit.
- **`nhl_spread` contract orientation**: Kalshi `KXNHLSPREAD-<DATE><AWAY><HOME>-<TEAM><K>` contracts settle YES on `TEAM wins by over (K - 0.5)`. Let `AWAY`/`HOME` come from the game event ticker (prefix/suffix match against the two team codes observed in the same game's `KXNHLTEAMTOTAL` ladder).
  - If `TEAM == HOME`: `home_handicap = -s` (`s = K - 0.5`); `side` unchanged (`yes` means `H - A > s`).
  - If `TEAM == AWAY`: `home_handicap = +s`; `side` inverted (`yes`→`no`, `no`→`yes`), keeping the exact same `model_p_asof`, `side_ask`, and `settled_y`. Check: `score_forward.py` defines `c = floor(-home_handicap) + 1 = floor(-s) + 1 = -int(s + 0.5) + 1`; so `no` on `home +s` is `H - A <= -int(s + 0.5) ⇔ A - H > s`, exact equivalence with `yes` on `AWAY wins by over s`.
- **`ask_size` on `no` side**: Kalshi's raw market JSON omits `no_ask_size_fp`, so `asof_archiver.py` records `ask_size: null` on `no` rows. Never fabricate depth; `convert_to_scorer.py` counts missing `ask_size` explicitly and records `0.0` only when clearly marked `ask_size_imputed_zero: true` so the ROI executable-ask gate (`ask_size >= 1`) excludes those rows conservatively.
- **`side_ask == 1.0` / `0.0`**: `score_forward.py` requires `0 < side_ask < 1`; rows with `side_ask` missing, `<= 0`, or `>= 1` are excluded and counted as `non_interior_ask`.
- **`market_type` mapping**: `team_total_alt` → `team_total`; `nhl_spread` → `game_spread`.
- **Decision time**: per Addendum A2, take the last snapshot per `(contract_id, side)` with `mins_before_tip >= 30.0` (and `<= 90.0`).
- **Embargo filters**: exclude NBA rows with `tip PT date < 2026-12-18` and NCAAB team-total rows with `tip PT date < 2026-12-17`.
- **P-band filter**: scoring gate counts restrict to `0.70 <= model_p_asof < 0.90`.
