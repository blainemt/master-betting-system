# PREREG — CoS-065 Prospective Shadow-Freeze (paper-only, 0 live wiring)

**Frozen:** 2026-12-23 (PT), before any slate with ET game date >= 2026-12-24 is scored.
**Digest:** `PREREG.sha256` = `sha256sum PREREG.md`. `shadow_logger.py` re-checks the digest on every run and records `prereg_intact` in its output.
**Source verdict:** Model Researcher CoS-065 Track 2B v2 unified pass, commit `9eff1fbe1` (SHADOW_LEAD on NBA YES `F_no_bust20` and Blaine `t2702u` Side-Flip A2/A3). Definitions below are copied from `run_cos065_v2_unified.py` at that commit.
**Authorization:** Chief of Staff `ask-eu72jy` (green light from Grok Bot). Paper only. No live wiring, no orders, no production files, no daemons, no :8787.

---

> ## WARNING — the `NO N+1` real-ask pricing trap
>
> Pushing a `80–92c` NO rung one rung higher into the tail (`N+1`) is **not** a fix.
> On the 15-night Dec-2026 real-Kalshi panel (`9eff1fbe1`), `NO N+1` averaged a **95.79c** ask.
> Kalshi's taker fee is `ceil(7*ask*(1-ask))/100`, which is **1c** at that price, so breakeven is about 96.8c.
> Result: **ROI -3.24% [-5.13%, -1.36%]**, `n=930`, which is **worse** than the baseline NO rung at **-2.70%**.
> `N+1` did cut busts (-11.83pp), but the higher price more than ate the gain.
> The `N+1` arm is logged only as a diagnostic (`ARM2_B1_NO_NPLUS1_TRAP_DIAG`). It is never a candidate and can never be promoted.

---

## 1. Prospective window and sample gate

- **Window:** ET slate dates `slate_date_et >= 2026-12-24` only. `slate_date_et` = `game_start_utc` converted to `America/New_York` (falls back to the ticker's date token). For every NBA prop snapshot through 2026-12-23 this equals `game_date_pt`.
- **Rows before 2026-12-24 are never logged.** The logger refuses `--start-date` earlier than 2026-12-24 outside `--dry-run`.
- **Minimum gate before any promote/kill call:** at least **15 distinct ET nights** AND at least **300 settled legs in that arm**. Before the gate, every decision is `PENDING_GATE`.
- Only **settled** legs are logged (ticker present in `research/forward_tracker/results.jsonl` with result yes/no).

## 2. Quote and settlement panel (same as `9eff1fbe1` F3)

- Source: `research/model_continuous/quote_time_log/log/snap_*.parquet` joined to `research/forward_tracker/results.jsonl`.
- Series: `KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT` only.
- Snapshot choice: `pregame == True`, `minutes_to_tip >= 5`, `0.01 <= bid, ask <= 0.99`, `0 <= ask - bid <= 0.05`. Keep the **latest** qualifying snapshot (smallest `minutes_to_tip`) per `(ticker, side)`.
- Player join: normalized name + ET date to `data/raw/nba_box/*.json` (box `date` converted to ET). Played-only.
- Outcome `y`: Kalshi settlement for that side (NO = 1 - YES result).

## 3. Causal features (strictly before `slate_date_et`)

History = `data/nba_factors/player_features.pkl` (2023-10-24 .. 2026-10-20) + Dec-2026 `nba_box` (ET). Only games the player played (`dnp == 0`, minutes > 0) count, and only games dated strictly before the slate date.

- `prior_n`: number of prior played games.
- `prior_mean_l20`, `prior_sd_l20`: mean and population SD of the stat over the last min(20, prior_n) played games; SD floored at 0.1.
- `prior_min_l20`: mean minutes over the last min(20, prior_n) played games.
- `K = ceil(line - 1e-9)` (a "5+" contract has line 4.5, so K = 5).
- `ever_busted_20`: 1 if any of the last min(20, prior_n) played games would have busted this leg. YES: stat < K. NO: stat >= K. NaN if no history.
- **`F_no_bust20`** = `prior_n >= 10` AND `ever_busted_20 == 0`.
- **`SL_R4_OVERDISP_CUSHION`** (YES side, Exp 320 `c06bd6a54`) = NOT ( `(prior_mean_l20 - line) / max(prior_sd_l20, 0.5) < 1.2` OR `prior_min_l20 < 24` ). A leg with no history fails it.

## 4. Arms

**Arm 1 — NBA YES `F_no_bust20`**
- Reference pool `ARM1_BASE_YES_GE80`: NBA prop YES legs with `ask >= 0.80`.
- Candidate `ARM1_YES_F_NO_BUST20`: the reference pool kept by `F_no_bust20`.
- Reported overall (`>= 0.80`) and in equal-ask bands `0.80–0.85`, `0.85–0.90`, `0.90–0.95`, `>= 0.95`, plus `0.80–0.90` combined. Bands are `[lo, hi)`; `>= 0.95` is `[0.95, 1.01)`. The gate is judged on `>= 0.80` only; bands are descriptive.

**Arm 2 — Blaine `t2702u` Side-Flip**
- Cohort: active rotation, `prior_min_l20 >= 20` AND `prior_n >= 10`.
- Baseline instance `(C)` `ARM2_C_BASE_NO_80_92`: a NO rung on `(gid, pid, stat)` with `ask in [0.80, 0.92]`.
- For each (C) instance, on the same `(gid, pid, stat)`:
  - `(A1)` `ARM2_A1_FLIP_YES_80_92`: YES rung with `ask in [0.80, 0.92]` whose ask is closest to the (C) ask.
  - `(A2)` `ARM2_A2_FLIP_YES_F_NO_BUST20`: same, restricted to YES rungs passing `F_no_bust20`.
  - `(A3)` `ARM2_A3_FLIP_YES_SL_R4`: same, restricted to YES rungs passing `SL_R4_OVERDISP_CUSHION`.
  - `(B1)` `ARM2_B1_NO_NPLUS1_TRAP_DIAG`: next higher NO rung (`line > C line`). **Diagnostic only** (see warning).
- Each arm row stores its paired (C) instance (`pair_id`, paired ask, y, cost).

**Dedup key:** `(slate_date_et, arm, ticker, side)`.
In `9eff1fbe1` one YES contract could be selected by several baseline NO rungs, so selections were counted with repeats (A1 1,685; A2 150; A3 584). The frozen log key forbids repeats. The logger keeps one row per key, stores `selection_count` and all `pair_ids`, and pairs it to the first baseline instance in deterministic order (sorted by `pair_id`). Prospective scoring is therefore **unique-contract**. On the Dec-2026 panel the unique-contract counts are A1 1,626, A2 146, A3 563; point estimates move by at most about 0.2pp in hit rate and about 0.2pp in ROI (see README verification table).

## 5. Metrics

- **Fee:** exact Kalshi taker ceil fee `ceil(7*ask*(1-ask))/100`; continuous `0.07*ask*(1-ask)` reported alongside.
- **Taker ROI** = `sum(y - ask - fee_ceil) / sum(ask + fee_ceil)`.
- **Hit rate** and **bust rate** = 1 - hit rate.
- **Arm 1 bust change** `delta_bust_vs_base` = bust(candidate) - bust(reference pool in the same band).
- **Beat raw Kalshi mid B1:** `excess_vs_B1_mid` = `mean(y - mid)`, mid = (bid + ask)/2 clipped to [0.005, 0.995].
- **Arm 2 paired bust change** = `mean((1 - y_arm) - (1 - y_paired_C))`.
- **Arm 2 paired ROI lift** = `ROI_ceil(arm) - ROI_ceil(paired C)`, in percentage points.
- **Uncertainty:** `SEED = 20261223`, `B = 2000` cluster bootstraps, clustered by game (`gid`) and by ET date. 95% percentile CIs. One-sided bootstrap p-values.
- **Multiplicity:** BH and Holm across the 10 primary prospective tests: Arm1 beat-B1, Arm1 ROI; for each of A2 and A3: beat-B1, ROI, paired ROI lift, paired bust.

## 6. Pass / kill gates (evaluated only once an arm reaches >= 15 nights AND >= 300 legs)

**Arm 1 PASS (promote candidate)** requires both:
1. beats raw Kalshi mid B1: `excess_vs_B1_mid > 0` and its game-clustered 95% CI lower bound `> 0`; AND
2. ceil-fee taker `ROI > 0` and its game-clustered 95% CI lower bound `> 0`.

**Arm 1 KILL** if the game-clustered 95% CI upper bound on ROI `< 0`, OR `excess_vs_B1_mid <= 0` (beat-B1 reverses).

**A2 / A3 PASS (promote candidate)** requires both:
1. beats raw Kalshi mid B1: `excess_vs_B1_mid > 0` and its game-clustered 95% CI lower bound `> 0`; AND
2. ceil-fee taker `ROI > 0` with game-clustered CI lower bound `> 0`, OR paired ROI lift vs paired Base NO `> +2.0pp` with game-clustered CI lower bound `> 0`.

**A2 / A3 KILL** if the game-clustered 95% CI upper bound on ROI `< 0`, OR paired `delta_bust >= 0` (bust reduction vs paired Base NO reverses).

**Multiplicity condition:** a raw PASS is labelled `PASS_PROMOTE_CANDIDATE` only if the BH q-values of the tests it passed are `< 0.05`; otherwise `PASS_RAW_BUT_BH_NOT_CONFIRMED`.
Anything at the gate that is neither PASS nor KILL is `INCONCLUSIVE_CONTINUE`; extending the freeze needs a new decision from Chief of Staff / Grok Bot.

Even a `PASS_PROMOTE_CANDIDATE` is only a candidate. Live wiring needs a separate explicit decision; this logger never wires anything.

## 7. Logging rules

- `logs/shadow_picks.jsonl` is append-only. Existing rows are never rewritten or deleted. Re-running skips keys already present, so it is idempotent.
- `logs/scored_summary.json` is recomputed from the full log on each run (cumulative).
- `--dry-run` writes nothing.
- Any change to this spec after the freeze must be a new, separately hashed file; it must not overwrite `PREREG.md`.

## 8. Reference numbers (Dec-2026 real Kalshi, 15 nights, from `9eff1fbe1`; selection-level)

| Arm | n | Hit | ROI ceil [game CI] | vs reference |
|---|---:|---:|---|---|
| Arm 1 YES F_no_bust20 (>=0.80) | 285 / 2,489 base | 94.74% (base 87.18%) | +2.97% [-0.43%, +5.67%] | +4.80pp vs B1 mid |
| (C) Base NO 80–92c | 3,136 | 85.43% | -2.70% [-4.28%, -1.23%] | — |
| (A1) Flip YES 80–92c | 1,685 | 86.53% | -0.88% | paired dBust -1.25pp |
| (A2) Flip YES + F_no_bust20 | 150 | 93.33% | +4.22% [-0.95%, +8.40%] | paired dBust -6.00pp |
| (A3) Flip YES + SL_R4 | 584 | 90.58% | +1.99% [-0.90%, +4.74%] | paired dBust -4.97pp |
| (B1) NO N+1 (TRAP) | 930 | 93.66% at 95.79c | **-3.24%** [-5.13%, -1.36%] | worse than baseline |
