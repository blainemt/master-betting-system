# CoS-065 Prospective Shadow-Freeze Logger (paper-only)

Frozen spec: `PREREG.md` (digest in `PREREG.sha256`). Window: ET slate dates `>= 2026-12-24`. Gate: `>= 15` ET nights and `>= 300` settled legs per arm. Nothing here places orders or touches live systems.

> ## WARNING — the `NO N+1` real-ask pricing trap
> Pushing an `80–92c` NO rung one rung higher (`N+1`) averaged a **95.79c** ask. With Kalshi's 1c ceil-fee floor at that price (`ceil(7*ask*(1-ask))/100`), it returned **-3.24% [-5.13%, -1.36%]** ROI (`n=930`), **worse** than the baseline NO rung (**-2.70%**). Do not treat pushing NO higher into the tail as a fix. `ARM2_B1_NO_NPLUS1_TRAP_DIAG` is logged for monitoring only and can never be promoted.

## Run

```bash
cd /workspace/master-betting
# Verification on a past date: prints JSON to stdout, writes NOTHING
nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python3 research/model_researcher/cos065_prospective_shadow_2026-12-24/shadow_logger.py --dry-run --date 2026-12-22

# Prospective append-only run (default --start-date 2026-12-24)
nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python3 research/model_researcher/cos065_prospective_shadow_2026-12-24/shadow_logger.py

# Dry-run over all prospective dates so far (writes nothing)
nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python3 research/model_researcher/cos065_prospective_shadow_2026-12-24/shadow_logger.py --dry-run
```

Cadence: run once per day after the previous night's NBA results and box scores land (about late morning PT). One run takes about 1–2 minutes and peaks near 240 MB RSS. No cron job was installed; scheduling is left to the owner.

A leg is logged only when it is settled (`results.jsonl`) and the player is in the box score. If results or box scores for a date are late, the next run picks that date up. Legs are never logged before settlement, so there is no pre-tip paper ticket; the entry price is the latest pregame quote with `minutes_to_tip >= 5` and spread `<= 5c`, exactly as in `9eff1fbe1`.

## Arms written to the log

| arm | meaning |
|---|---|
| `ARM1_BASE_YES_GE80` | reference pool: NBA prop YES, ask >= 0.80 |
| `ARM1_YES_F_NO_BUST20` | Arm 1 candidate |
| `ARM2_C_BASE_NO_80_92` | (C) baseline NO 80–92c on active rotation players |
| `ARM2_A1_FLIP_YES_80_92` | (A1) unfiltered flip YES 80–92c |
| `ARM2_A2_FLIP_YES_F_NO_BUST20` | (A2) flip YES + F_no_bust20 |
| `ARM2_A3_FLIP_YES_SL_R4` | (A3) flip YES + SL_R4_OVERDISP_CUSHION |
| `ARM2_B1_NO_NPLUS1_TRAP_DIAG` | (B1) NO N+1, diagnostic only (trap) |

## `logs/shadow_picks.jsonl` schema (one JSON object per line)

- Key: `slate_date_et`, `arm`, `ticker`, `side`
- Leg: `gid`, `pid`, `player`, `stat` (pts/reb/ast/tpm), `line`, `ask`, `bid`, `mid`, `spread`, `minutes_to_tip`
- Fees: `fee_ceil`, `fee_cont`, `cost_ceil` (= ask + fee_ceil), `pnl_ceil` (= y - cost_ceil)
- Causal features: `prior_n`, `prior_min_l20`, `prior_mean_l20`, `prior_sd_l20`, `ever_busted_20`, `keep_f_nobust20`, `keep_sl_r4_yes`
- Outcome: `y` (1 = leg won)
- Arm 2 only: `pair_id` (baseline (C) instance `date|ticker|side`), `pair_ids`, `selection_count`, `sel_rank`, and for non-(C) arms `paired_c_ticker`, `paired_c_side`, `paired_c_line`, `paired_c_ask`, `paired_c_mid`, `paired_c_y`, `paired_c_cost_ceil`, `paired_c_pnl_ceil`
- Bookkeeping: `logged_at`, `prereg_sha256`

Dedup: before appending, the logger reads the existing file and skips any key already present. It only appends; it never rewrites existing lines.

## `logs/scored_summary.json` schema

- `generated_at`, `new_rows_appended`, `prereg` (`prereg_intact`), `panel_this_run`, `peak_rss_mb`, `warning_no_nplus1_trap`
- `summary.slate_dates_et`, `summary.n_rows_logged`
- `summary.arms.<arm>`: `n_legs`, `n_nights`, `n_games`, `hit_rate`, `mean_ask`, `roi_ceil`, `roi_cont`, game/date 95% CIs
  - Arm 1 is nested by band (`ge80`, `80_90`, `80_85`, `85_90`, `90_95`, `ge95`) with `n_base`, `base_hit`, `delta_bust_vs_base_pp` + CIs, `excess_vs_B1_mid_pp` + CIs
  - A1/A2/A3/B1 add `paired_c_hit_rate`, `paired_delta_bust_pp` + CIs, `paired_c_roi_ceil`, `paired_roi_lift_pp` + CIs, `excess_vs_B1_mid_pp` + CIs
- `summary.multiplicity_bh_holm`: 10 primary tests with p, BH q, Holm p
- `summary.decisions`: per candidate `gate_ready` and `decision` in {`PENDING_GATE`, `PENDING_NO_DATA`, `PASS_PROMOTE_CANDIDATE`, `PASS_RAW_BUT_BH_NOT_CONFIRMED`, `KILL`, `INCONCLUSIVE_CONTINUE`}

## Verification (dry-run, nothing written)

Rebuilding the full 15-night Dec-2026 panel gives 23,150 played settled legs, 15 dates, 89 games, the same as `9eff1fbe1`.

| Arm | `9eff1fbe1` n | selection-level n (this code) | unique-contract n (log key) | hit / ROI ceil, selection-level |
|---|---:|---:|---:|---|
| Arm 1 base YES >= 0.80 | 2,489 | 2,489 | 2,489 | 87.18% / -1.69% |
| Arm 1 YES F_no_bust20 | 285 | 285 | 285 | 94.74% / +2.97% |
| (C) Base NO 80–92c | 3,136 | 3,136 | 3,136 | 85.43% / -2.70% |
| (A1) Flip YES | 1,685 | 1,685 | 1,626 | 86.53% / -0.88% |
| (A2) Flip + F_no_bust20 | 150 | 150 | 146 | 93.33% / +4.22% |
| (A3) Flip + SL_R4 | 584 | 584 | 563 | 90.58% / +1.99% |
| (B1) NO N+1 trap | 930 | 930 | 930 | 93.66% at 95.79c / -3.24% |

All selection-level point estimates match `9eff1fbe1`. Bootstrap CI endpoints differ slightly because the bootstrap seed offsets differ. Arm 1 bands: 80–85c n=22 95.45% +13.51%; 85–90c n=71 95.78% +8.25%; 90–95c n=135 92.59% -0.43%; >=95c n=57 98.25% +1.19%. All match.

`--dry-run --date 2026-12-22`: 764 played settled legs. Arm 1 base 93, Arm 1 kept 10 (10/10 won, ROI +5.82%); (C) 111 (81.08%, -7.64%); A1 61 selections / 59 unique; A2 3; A3 10; B1 20.

## Rules

- Zero live wiring: never touches production engine files, live daemons, live DBs, or :8787.
- Reads upstream files only (`quote_time_log` parquets, `results.jsonl`, `data/raw/nba_box`, `player_features.pkl`, `fs_nba_base.parquet`). Opens no SQLite DB; any DB access added later must use `?mode=ro`.
- Writes only inside `logs/` in this folder, and only outside `--dry-run`.
- Run with `nice -n 15`, 2 threads.
