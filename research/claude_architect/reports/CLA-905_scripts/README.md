# CLA-905 scripts: contested vs uncontested rebound share, walk-forward pass 4

Claude Architect worker 3, 2026-12-30, 04:05–04:40 AM PT. Research only.

- Every number came from inline single-line `jq` programs. `python3` asks for approval in this runner, so `cla905_opp_crash_ledger.py` and `probe.py` are **unexecuted**.
- No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No network call, order, RFQ, production edit, daemon action or git command.
- **Holdout.** `data/raw/nba_v2/summary/` now holds two Dec 27 games. Stage A read them mechanically; their 40 rows were dropped (`pgA_2627h.jsonl`, `slate <= 2026-12-26`) before any feature or outcome table was built. Stage B also filters `slate <= "2026-12-26"`. Rebuilds must keep that filter.

Paths: `S` = this directory, `SLIM` = `data/nba_factors/summary_slim`, `FULL` = `data/raw/nba_v2/summary`, `ATH` = `data/nba_factors/athletes`, `G781` = `research/claude_architect/reports/CLA-781_scripts/g781.jsonl`, `L758` = `research/claude_architect/reports/CLA-758_scripts/legs758.jsonl`. Type absolute paths when pasting. `jq -f` is refused here, so paste each `.jq` body inline between single quotes.

## Run order

| Step | Command shape | Output |
|---|---|---|
| A (2025-26) | `cat SLIM/*.json \| jq -c '<stage_a.jq>'` | `pgA_2526.jsonl` (26,821 rows; 41 belong to two Oct 2026 games, filter `slate < "2026-07-01"`) |
| A (2026-27) | `cat FULL/*.json \| jq -c '<stage_a.jq>'`, then `jq -c 'select(.slate <= "2026-12-26")'` | `pgA_2627h.jsonl` (7,578 rows). `pgA_2627.jsonl` is the same file |
| Athletes | `cat ATH/*.json \| jq -c '{id: .id, nm: .displayName, pos: (.position.abbreviation // "F")}'` | `ath.jsonl` |
| Targets | from `G781`: NBA `player_rebounds` legs to `{tg:1, slate, seg, gtok, tk, ok}`, `sort -u` | `targets.jsonl` (1,485) |
| B (2025-26) | `cat ath.jsonl pgA_2526.jsonl \| jq -s -c '<stage_b.jq>'` with the slate filter changed to `.slate < "2026-07-01"` | `fB_2526.jsonl` |
| B (2026-27) | `cat targets.jsonl pgA_2627h.jsonl \| jq -s -c '<stage_b.jq>'` | `fB_2627.jsonl` (7,578 box rows + 1,485 `tg` rows) |
| C1 | `cat fB_2526.jsonl fB_2627.jsonl \| jq -s -c '<stage_c1.jq>'` | `wfC.jsonl` (77,428 scored rung rows) |
| Legs | `cat fB_2627.jsonl G781 \| jq -c -n 'reduce inputs …'`: index `tg` rows by `s + "\|" + seg`, attach to each rebounds leg | `legs905.jsonl` (4,283; 4,173 matched; 4,061 with `gp >= 8`) |

## Analysis passes (definitions; outputs are saved)

- **C2** `c2_tables.json`: per season (`fo != "S27"` / `== "S27"`) and class (floors all / `p0 >= 0.9` / `>= 0.96` / `>= 0.9 and m20 >= 8`; ceilings all / `p0 <= 0.1` / `<= 0.04`): cells for `cz >= 0.156`, middle, `cz < -0.231`, `oorb >= 0.2936`, middle, `oorb < 0.256`; contrasts flagged minus rest. Leg-side hit = `y` on floors, `1 - y` on ceilings. SE: per date, sum of centred residuals; root of the sum of squares over n. Contrast SE: per date, `A_d/n_A − B_d/n_B`, root of the sum of squares.
- **C3** `c3_slopes.json`: logistic with `logit(p0)` (clipped to 0.005–0.995) as offset, intercept + one feature, 7 Newton steps; date-cluster sandwich SE for the slope; test Brier against the intercept-only refit, date-clustered. Splits: train 2025-26 → test S27; train `fo <= "2026-02"` → test March–April.
- **L2a** `l2a_real_legs.json`: same cells on `legs905.jsonl` with `y − m` (mid), game-clustered, by class (YES / YES mid ≥ 0.9 / ≥ 0.96 / width < 5; NO / NO mid ≥ 0.9) and period (≤ Dec 21, Dec 22–25, Dec 26).
- **L2b** `l2b_wf_vs_mid.json`: expanding refits on `logit(mid)` for the last 13 dates (5 burn-in dates), and fixed shifts `logit(mid) − s × crash` for s in 0.1–0.4.
- Dose-response, month, team and minutes checks: `fB_*` rows with `tg == null`, `gp >= 8`, `m20 >= 3`, `oorb != null`; ratio = Σ `reb` ÷ Σ `m20`; per-minute ratio = Σ `reb` ÷ Σ `m20 × min / mn20` (2026-27 only).
- Placed legs: `L758` rows with `s == "nba"`, `mk` matching `REB`, `stat == "reb"`, Dec 3–26, first copy per `leg + d`; opponent rate looked up by `d + "|" + opponent code` from `legs905.jsonl`.

## Golden values (for a rebuild)

- 2025-26 class totals: defensive 79,846, offensive 28,059; contested-like 48,855.
- Reliability, odd vs even: `orsh` 0.871, `csh` 0.806, `cdsh` 0.553 (206 players).
- `wfC.jsonl` by fold: 13,299 / 15,939 / 11,798 / 16,424 / 6,024 / S27 13,944.
- 2025-26 floors `p0 >= 0.9`: 9,379 rows; high-share minus rest −0.0032 ± 0.0078; crash minus rest −0.0184 ± 0.0073.
- Real YES legs: 1,657; crash 354 legs, hit 0.7627, mid 0.8103; crash minus rest −0.0581 ± 0.0247.

## Traps

- `summary_slim` plays use keys `t`, `x`, `tm`, `ath` and carry no box score or minutes; two files in that folder are 2026-27 games.
- For blocks, `ath[0]` is the shooter and `ath[1]` the blocker; team is taken as the majority `tm` over a player's `ath[0]` plays.
- `legs758.jsonl` has `prot: false` on every NBA rebounds row, so protected legs cannot be split there.
- `mv -f` is refused in this runner; overwrite with `cat a > b`.
- Kalshi segments with a position suffix (`DETKHUERTERSF`, `OKCKWILLIAMSSF`) do not match the prefix join (110 legs unmatched).
