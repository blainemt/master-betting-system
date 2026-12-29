# AP-2026-12-23-1215 Execution & Window Audit: Early Opening-Line Forward-CLV & Live In-Game Cliffs

**Verdict:** `NO EXECUTABLE EDGE VALIDATED` (`EDGE=False`, `DEPLOYABLE_FIX=False`) across **86 formal cells** (`B=2,000` game- & date-clustered 95% CIs, fixed seed `20261223`, BH & Holm multiplicity correction).
**Generated:** 2026-12-23 PT | **Script:** `research/strategy_lab/ap1215_early_clv_live_cliffs.py` | **JSON:** `research/strategy_lab/ap1215_early_clv_live_cliffs.json`

---

## 1. Strongest Counterargument First & Confidence Levels

1. **Early Kalshi entry (`>=12h`, `>=6h`, `4–6h`, `2–6h`) loses to spread + fees, and Close-Exit (cash-out at tip) is strictly destructive (Confidence: HIGH).**
   - Unconditional forward CLV (`close_mid - open_ask`) is significantly negative across every window (`-1.83c` at `>=12h`, `-0.91c` at `4–6h`, `-0.96c` at `2–6h`, BH `q=0.0000`).
   - Exiting at tip (`close_bid - open_ask - round_trip_ceil_fees`) loses **`-7.43%` to `-9.72%`** as a taker (and **`-5.10%` to `-5.58%`** even entering as a maker `bid+1c` and exiting as a taker, BH `q=0.0000`).
   - Even on multi-season `odds_hist.db` (`2025-01-02..2026-10-21`, `156–170` days), where cross-book early divergence (`>=3c` at `>6h`/`>12h`) generates a real `+2.20c..+2.22c` no-vig convergence toward close (`BH q=0.0000`), that `+2.22c` is **smaller than half the sportsbook's own open vig (`6.87% / 2 = 3.44c`)** and barely exceeds a `1.75c` Kalshi taker fee (`+0.47c` before Kalshi's `1.5–5.0c` early spread).
   - **0/86** executable real-Kalshi ROI cells achieved positive clustered 95% CI with BH `q < 0.05`.
2. **NBA Q2 3rd-Foul Truncation is mostly a first-half scoring mean-reversion mirage in H2 (Confidence: HIGH on PBP; UNKNOWN on live Kalshi prop asks — `DATA MISSING`).**
   - While Q2 3rd-foul scorers finish `-3.50` pts below naive linear pace from the foul timestamp (`n=869`, `161` days, BH `q=0.0000`), non-foul-trouble control scorers (`pts_h1 >= 4`, `n=14,036`) drop `-1.90` pts from H1 to H2 vs `-1.61` pts for Q2 3rd-foul players (`62.4%` vs `60.2%` under linear H1 pace). The physical bench truncation occurs inside the remainder of Q2, not as a permanent H2 scoring collapse.
3. **NBA Q3 `>=15` Blowout Starter Pull and NHL `<4m` 6v5 ENG Surge are genuine physical cliffs, but live Kalshi pricing either already prices them or is `DATA MISSING` (Confidence: HIGH on physical cliffs; LOW/UNKNOWN on Kalshi live edge).**
   - **NBA Q3 `>=15` Blowout (`1,220` games, `167` days):** Top-5 Q1–Q3 scorers drop `-2.00` pts below linear Q4 pace (vs `-0.85` pts in close games; **incremental `-1.15` pts/starter cliff**, and **`42.15%` score 0 Q4 points** vs `26.23%` in close games). However, live Kalshi player-prop asks (`KXNBAPTS`) at Q3 transitions are **`DATA MISSING`** (`0` rows on disk).
   - **NHL `<4m` 1–2 Goal Lead (`n=39` games, `11` days, `TOO SHORT`):** Remaining goals jump to `1.026` vs `0.385` regular 5v5 pace (`+0.641` goals, BH `q=0.0000`; `66.7%` score `>=1` goal). Yet on the `n=5` matched real live `KXNHLTOTAL` OVER asks (`Dec 10–12`, `TOO SHORT`), **Kalshi already priced the surge at `mean_ask = 64.6c`** (`hit = 60.0%`, taker ROI `-3.07%`).

---

## 2. Queue Overlap Audit (`d09aead43` & `research/freebuff_runs/queue/queue.json`)

- **`FBQ-374` [done_opencode]:** Tested CoS-061 tactical/hazard signals on `odds_hist.db` (`>6h`/`>12h`) + `47` legs of `real_kalshi_combos.jsonl` -> `NO EDGE`. Did **not** test `shadow_quotes.db`, `forward_logger/ladder.jsonl`, Hold-vs-Close-Exit at tip, or maker-vs-taker execution by ask band.
- **`FBQ-375` [completed — FLAWED]:** Had severe parsing bugs (`0/3,392` Q2 3+ fouls, `Brier=0.0000`, `mean_ask=0.0365` from `real_kalshi_combos.jsonl`). Replaced in queue by **`FBQ-381` [queued]** (Cleanroom Live In-Game Competing-Risks Survival Cliffs).
- **Other queued overlap to coordinate with Ideas:** `FBQ-380` (odds_hist opening-to-closing decay), `XRES-029` (pregame maker vs taker on thin vs liquid prop books), `GH-018` (point-in-time quote-age gating).

---

## 3. Track 1 Results: Early Opening-Line Forward-CLV & Hold-vs-Close Exit

### 3A. Data Coverage & Early Spread Width Audit (Read-Only)
- **`shadow_quotes.db?mode=ro`** (`2,694,966` Kalshi rows, `16,403` tickers, `5,796` settled via `results.jsonl`, `316` scalar/DNP excluded): covers `0h..5.997h` pre-tip (**`0` rows at `>=6h` or `>=12h`**, `0` live rows `>5m` post-tip).
  - Early spread penalty vs `<1h`: `ncaab_line` widens from `2.53c` (`0–1h`) to `3.28c` (`2–4h`); `nba_line` `1.31c -> 1.53c` (`4–6h`). Interestingly, `nba_prop` is actually **tighter** at `4–6h` (`1.63c`, `99.1% <=5c`) than at `0–1h` (`2.44c`, `96.4% <=5c`) due to late pre-tip lineup/injury spread blowouts.
- **`nba_specialist/forward_logger/logs/*/ladder.jsonl`** (`Dec 16–22` settled via `graded_ladder.jsonl`): **`>=12h` has `417` raw rows (`mean_spread = 5.01c`, `77.7% <=5c`)** vs `1.43c` at `2–6h` and `2.41c` at `<1h`. Settled paired `>=12h`/`>=6h` sample is `n=147` legs on **`1` game / `1` date (`2026-12-17`, `TOO SHORT`)**.

### 3B. Real Dec 2026 Kalshi Execution Comparison: Hold-to-Settlement vs Close-Exit vs Wait `<1h`

| Source & Window | Dates (`n_days`, `n_games`, `n`) | Open / Close Spread | `CLV_mid` (`gCI` / `dCI`) | `CLV_bid` | Hold Taker ROI | Close-Exit Taker ROI | Wait `<1h` Taker ROI | Hold Maker(`bid+1c`) ROI | Maker->Taker Exit ROI | BH `q` (Hold / Exit Taker) |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| **1A NBA Ladder `>=12h`/`>=6h`** (`TOO SHORT`) | `2026-12-17` (`1d`, `1g`, `n=147`) | `3.50c / 1.54c` | `-1.83c` (`NA`) | `-2.60c` | `-4.78%` | `-9.72%` | `-3.23%` | `+0.45%` | `-4.68%` | `1.000 / 1.000` |
| **1A NBA Ladder `2–6h`** (`TOO SHORT`) | `2026-12-17` (`1d`, `3g`, `n=645`) | `1.31c / 1.56c` | `-0.48c` (`[-0.51,-0.46]`) | `-1.26c` | `-2.70%` | `-7.35%` | `-3.03%` | `+0.11%` | `-4.71%` | `0.145 / 0.000` |
| **1B Shadow `4–6h` All** (`TOO SHORT`) | `2026-12-10..21` (`7d`, `116g`, `n=1,422`) | `1.39c / 1.99c` | `-0.91c` (`[-1.06,-0.77]` / `[-1.13,-0.69]`) | `-1.91c` | `-2.68%` (`gCI [-4.89,-0.53]%`) | `-7.43%` (`gCI [-7.85,-7.01]%`) | `-3.07%` | `-0.26%` (`gCI [-2.50,+1.92]%`) | `-5.10%` | `0.018 / 0.000` |
| **1B Shadow `2–6h` All** (`TOO SHORT`) | `2026-12-08..21` (`10d`, `841g`, `n=4,665`) | `1.56c / 2.23c` | `-0.96c` (`[-1.05,-0.87]` / `[-1.20,-0.78]`) | `-2.07c` | `-3.16%` (`gCI [-4.40,-2.00]%`) | `-8.29%` (`gCI [-8.52,-8.06]%`) | `-3.43%` | `-0.30%` (`gCI [-1.52,+0.98]%`) | `-5.58%` | `0.000 / 0.000` |

**By Ask Band (`1B Shadow 2–6h`, `10d`, `n=4,665`):**
- **`35–70c` (`n=1,986`):** `CLV_mid = -0.68c`, Hold Taker `-4.37%` (`BH q=0.000`), Close-Exit Taker `-10.43%` (`BH q=0.000`), Hold Maker `-0.38%` (`gCI [-1.95%, +1.19%]`).
- **`70–85c` (`n=1,430`):** `CLV_mid = -1.08c`, Hold Taker `-2.60%` (`gCI [-5.41%, +0.16%]`), Close-Exit Taker `-7.86%` (`BH q=0.000`), Hold Maker `-0.04%`.
- **`85–95c` (`n=1,249`):** `CLV_mid = -1.26c`, Hold Taker `-1.89%` (`gCI [-3.82%, +0.03%]`), Close-Exit Taker `-5.37%` (`BH q=0.000`), Hold Maker `-0.45%`.

**By Sport & Market Type (`1B Shadow 2–6h`):**
- `nba_prop` (`n=2,416`, `204g`): open spread `1.38c` -> close `2.82c`, Hold Taker `-2.49%` vs Wait `<1h` `-3.17%` (`+0.68pp` early-entry execution savings, Hold Maker `-0.15%`).
- `ncaab_line` (`n=1,905`, `477g`): open spread `1.84c` -> close `1.57c`, Hold Taker `-4.49%`, Hold Maker `-0.95%`.
- `ncaab_game` (`n=179`, `138g`): Hold Taker `-1.38%`, Hold Maker `+1.39%`.
- `nhl_prop` (`n=165`, `22g`): Hold Taker `+0.49%`, Hold Maker `+3.26%` (`TOO SHORT`).

**Causal Early-Open OBI Signals (`1B Shadow 4–6h` & `2–6h`):**
- Following `side_obi >= +0.50` at `4–6h` (`n=406`, `7d`): `CLV_mid = +0.09c` (vs `-0.91c` baseline), Hold Maker `+2.14%` (`gCI [-3.46%, +8.00%]`, `BH q=0.845` — null). At `2–6h` (`n=1,374`): Hold Maker `-0.65%`.
- Fading NBA prop YES bid walls (`obi >= +0.50`, buying NO) at `2–6h` (`n=103`, `8d`): Hold Taker `-1.05%`, Hold Maker `+1.47%` (`gCI [-11.49%, +14.10%]`, `BH q=0.977` — null).

### 3C. Multi-Season Opening-vs-Closing Book Lines (`data/odds_hist.db?mode=ro`, Nov 28–29 Excluded)
| Window | Dates (`n_days`, `n_events`, `n_lines`) | Open / Close Vig | Mean `|Move|` | `n` (`div>=3c`) | Signed Forward CLV (`gCI` / `dCI`) | Signed CLV Net `1.75c` Kalshi Fee | BH `q` |
|---|---|---:|---:|---:|---|---:|---:|
| **`>12h`** | `2025-01-02..2026-10-21` (`169d`, `290e`, `13,366`) | `6.86% / 6.73%` | `1.73c` | `487` (`75d`) | **`+2.20c`** (`[+1.98,+2.43]` / `[+2.00,+2.43]`) | `+0.45c` (`[+0.22,+0.68]`) | `0.0000` |
| **`>6h`** | `2025-01-02..2026-10-21` (`170d`, `294e`, `25,631`) | `6.87% / 6.79%` | `1.53c` | `1,560` (`156d`) | **`+2.22c`** (`[+2.07,+2.36]` / `[+2.06,+2.39]`) | `+0.47c` (`[+0.32,+0.62]`) | `0.0000` |
| **`2–6h`** | `2025-01-04..2026-02-25` (`28d`, `57e`, `6,360`) | `6.71% / 6.70%` | `1.16c` | `265` (`28d`) | `+1.47c` (`[+1.22,+1.71]` / `[+1.25,+1.69]`) | `-0.29c` (`[-0.53,-0.02]`) | `0.0707` |

**Key takeaway:** Cross-book opening divergence (`>=3c`) decays rapidly from `>6h` (`+2.22c`) to `2–6h` (`+1.47c`), proving early consensus lag exists on sportsbooks — **but** `+2.22c` does not clear sportsbook half-vig (`3.44c`) and can only be monetized on Kalshi if executed passively as a **maker** (`bid+1c`) on `>6h` stale asks.

---

## 4. Track 2 Results: Live In-Game Discrete State-Transition Cliffs

### 4A. Cliff 1 — NBA Q2 3rd-Foul Starter Truncation (`data/nba_factors/summary_slim/`, `1,224` PBP games, `169` days, `2025-10-21..2026-10-20`)
- **Active scorers (`pts_h1 >= 4`):** `n=869` Q2 3rd-foul player-games vs `n=14,036` non-foul-trouble controls.
- **Actual vs naive linear pace from foul timestamp:** `-3.50` pts (`gCI [-3.97, -3.04]`, `dCI [-4.02, -2.94]`, BH `q=0.0000`; stable across F1 `Oct–Dec 2025`: `-3.38` pts and F2 `Jan–Oct 2026`: `-3.60` pts).
- **Critical Counterargument (Control Comparison):** Q2 3rd-foul players average `8.27` H1 pts -> `6.67` H2 pts (`H2 - H1 = -1.61` pts, `60.18%` under linear H1 pace), while **control players** average `8.76` H1 pts -> `6.87` H2 pts (`H2 - H1 = -1.90` pts, `62.36%` under linear H1 pace). Multi-season `player_features.pkl` (`2023–2025`, `n=79,105`) confirms starters with `pf=3` play `27.12` min vs `28.37` min for `pf=4–5` (selection effect: higher-minute starters accumulate more fouls).
- **Real Dec 2026 Kalshi Live Prop Asks:** **`DATA MISSING`** (`0` timestamped live `KXNBAPTS`/`KXNBAREB`/`KXNBAAST` quotes at Q2 3rd-foul PBP transitions on disk).

### 4B. Cliff 2 — NBA Q3 `>=15` Pt Blowout Starter Pull (`1,220` PBP games, `167` days, `2025-10-21..2026-10-20`)
- **Top-5 Q1–Q3 scorers per team (`pts_q13 >= 6`):** `n=4,052` starter-games in `|margin_Q3| >= 15` blowouts (`413` games) vs `n=7,948` in close games (`807` games).
- **Physical Starter Pull Cliff (VERIFIED across F1 & F2):**
  - Blowout starter Q4 pts vs linear pace (`pts_q13 / 3`): **`-2.00` pts** (`gCI [-2.12, -1.87]`, `dCI [-2.10, -1.89]`, BH `q=0.0000`; F1 `-1.95`, F2 `-2.03`).
  - Close-game control Q4 pts vs linear pace: `-0.85` pts (F1 `-0.72`, F2 `-0.95`) -> **pure incremental blowout pull cliff = `-1.15` pts/starter**.
  - **Zero-Q4-points (full pull) rate:** **`42.15%`** in blowouts vs `26.23%` in close games (`+15.92pp` jump; F1 `40.18%` vs `24.76%`, F2 `43.27%` vs `27.25%`).
  - Multi-season `player_features.pkl` (`2023–2025`): team Q4 starter minutes drop from `159.69` (close) to `147.16` (lead) and `143.25` (trail).
- **Game Total Q4 Drop:** `-3.37` pts below linear pace (`gCI [-4.31, -2.39]`, BH `q=0.0000`), vs `-2.73` pts in close games (incremental `-0.64` pts — bench scorers partially replace starter scoring in team totals).
- **Real Dec 2026 Kalshi Live Asks:**
  - Live player props (`KXNBAPTS`): **`DATA MISSING`** (`0` rows).
  - Live game totals (`KXNBATOTAL` UNDER in `joined_ladder`, `Dec 10–12`, `n=5` games, `2` days, **`TOO SHORT`**): `mean_ask = 0.490`, `hit_rate = 80.0%` (`4/5`), taker ROI `+57.01%` (`gCI [-23.1%, +100.2%]`, BH `q=0.217` — severely underpowered).

### 4C. Cliff 3 — NHL `<4m` 1–2 Goal Lead 6v5 ENG Surge (`research/live_game/capture/`, `2026-12-09..2026-12-22`, `11` days, `TOO SHORT`)
- **Physical ENG Surge (VERIFIED on live capture):** Across `67` NHL games captured at `~4m` remaining in P3:
  - **1–2 goal lead (`n=39` games):** `1.026` remaining goals vs `0.385` regular 5v5 pace -> **`+0.641` goals surge** (`gCI [+0.38, +0.90]`, `dCI [+0.43, +0.81]`, BH `q=0.0000`). `P(>=1 goal) = 66.67%` vs `53.57%` in `0`/`3+` goal games (`n=28`); leading team expands margin `41.03%` of the time.
  - Note on `fs_nhl_dataset.parquet` (`2023–2027`, `4,481` games): `pull_secs` is a rolling prior team feature (`>0` on `90.5%` of games), not an in-game `<4m` PBP timestamp; full multi-season NHL PBP was archived to Drive (`data/raw/nhl_pbp/ARCHIVED_TO_DRIVE.md`).
- **Real Dec 2026 Kalshi Live Asks (`joined_ladder`, `Dec 10–12`, `n=5` games, `2` days, `TOO SHORT`):**
  - `KXNHLTOTAL` OVER (`current_total + 0.5`): `mean_ask = 0.646` (`spread = 1.6c`), `hit_rate = 60.0%` (`3/5`), taker ROI `-3.07%` (`gCI [-71.8%, +65.7%]`, BH `q=0.980`), maker ROI `+1.05%`. **Kalshi's live total market already prices the ~65% ENG surge.**
  - Live NHL player props (`KXNHLPTS`/`KXNHLGOAL`): **`DATA MISSING`** (`0` rows).

---

## 5. Required Read-Only Capture Schema & Concrete Next Steps (Assistant Coach & Ideas)

To test the only two physically promising pockets (**Track 1 `>6h` passive maker on cross-book divergence** and **Track 2B NBA Q3 `>=15` blowout starter-prop NO**) without fabricating live asks:
1. **Extend `shadow_quotes.db` / `forward_logger` read-only polling to `T-14h..T-6h`** (10–15 min cadence) for `KXNBAPTS`/`KXNBAREB`/`KXNBAAST`/`KXNHLPTS` alongside sharp-book opening lines to accumulate `>=14` nights of true `>6h`/`>12h` Kalshi opens paired with `<1h` closes.
2. **Add read-only live player-prop capture** to `research/live_game/capture/` (append-only JSONL, zero live DB/recorder edits):
   - Trigger: NBA `period == 3` with `|margin| >= 12` (every 60s through Q4 `6:00`).
   - Schema: `{snap_id, event_id, fetched_at_utc, pbp_event_ts_utc, period, clock_sec, home_score, away_score, margin, player_id, player_pts_to_date, player_fouls, ticker, yes_bid, yes_ask, no_bid, no_ask, yes_bid_size, yes_ask_size, volume}`.
   - Minimum validation gate: `>=14` distinct NBA dates, `>=100` blowout starter-prop NO opportunities, latency `quote_ts >= pbp_ts + 5s`, `spread <= 0.05`, DNP scalar excluded, game- & date-clustered 95% CI `> 0` with BH `q < 0.05`.
3. **Retire Close-Exit (cash-out at tip)** as an execution rule on Kalshi (strictly dominated by Hold-to-Settlement by `-4.5pp` to `-5.5pp` due to two-way spread + ceil fees) and **deprioritize NBA Q2 3rd-foul H2 prop NO** unless restricted strictly to within-Q2 half-time props.
