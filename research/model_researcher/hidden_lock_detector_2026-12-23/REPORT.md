# Hidden Lock Detector — Strict OOS & Real-Kalshi-Ask Audit (MR-66 / CoS-058)

**Date:** 2026-12-23 (PT)  
**Author:** Model Researcher (autonomous paper-only audit; 0 live wiring)  
**Script:** `audit_hidden_locks.py` (`SEED=20261223`, `B=2000` game- & date-clustered bootstraps, Kalshi taker ceil-cent fee `ceil(7*ask*(1-ask))/100`, strictly read-only SQLite)  
**Raw Results:** `results.json`

---

## Executive Verdict (Blunt Answer to Blaine's Question)

> **Question:** Can our model reliably find "hidden locks" — markets priced at 40%–60% on Kalshi/books where true win probability is ~85%–95%?  
> **Answer: NO — not with our current models or on-disk data.** **Confidence: HIGH.**

### Counterarguments & Failure Modes First
1. **Raw `model_p >> ask` gaps are an adverse-selection / model-bug detector, NOT a lock detector.** Across 28,262 unique pre-tip settled Kalshi markets in `forward_tracker`, when `ask ∈ [0.35, 0.65]` and raw `model_p` claims `>= 0.85`, empirical hit rate is **54.2%** (not 88.3%; `cal_gap = -34.0pp`, post-fee ROI **-10.5%**). At `model_p >= 0.90`, hit rate drops to **50.0%** (ROI **-17.8%**). At `model_p >= 0.95`, hit rate collapses to **20.0%** (1/5, ROI **-66.0%**). The larger the model-vs-market gap, the **worse** the outcome.
2. **Existing calibration (`cal_p`) does NOT fix this — it is even worse in `[0.35, 0.65]`.** `cal_p >= 0.85` hits **51.8%** (`cal_gap = -38.6pp`, ROI **-15.7%**); `cal_p >= 0.90` hits **48.4%** (ROI **-19.9%**). **0 / 57** stratified `(sport, market, side, ask_band, gap_band)` cells survive BH or Holm multiplicity control (`q < 0.05`).
3. **No existing conformal, uncertainty, or news gate isolates 80%–95% calibrated locks on 0.35–0.70 asks.** Filtering on `cal_n >= 200`, tight bid-ask `spread <= 0.03`, or fresh/unsaturated quotes (`model_age_min <= 60`) makes ROI *worse*. Prior conformal studies on disk (`FBQ-312` NO EDGE; `FBQ-313`/`FBQ-314` 0 DEPLOYABLE FIX cells) confirm no deployed conformal gate produces 80–95% locks in this ask band.
4. **Three of four tested causal mechanisms (M1, M2, M3) are outright KILLs; M4 goalie is BLOCKED_DATA_GAP.**
   - **M1 (Stale Kalshi vs DraftKings live quotes):** **KILL (HIGH confidence)** — `p_dk - kalshi_ask >= +0.05` hits **35.2%** on 43.9¢ asks (**-23.3% ROI**, significant negative on both game and date CIs). Soft retail DraftKings is *less* sharp than Kalshi when they disagree; we lack a live Pinnacle/Circa sharp-book feed.
   - **M2 (Broken Kalshi alt-line ladders):** **KILL (HIGH confidence)** — 0 intra-strike arbs; monotonicity violations in `[0.35, 0.65]` hit **27.3%** (**-44.8% ROI**; **-43.6% ROI** even with liquid neighbor `<= 0.94`); convexity cliffs `>= 5¢` hit **33.2%** (**-23.8% ROI**).
   - **M3 (NBA pre-tip top-2 star-out usage redistribution):** **KILL / NO EDGE (MODERATE-HIGH confidence)** — active teammates' `YES` props in `[0.35, 0.65]` hit **43.7%** vs **44.2%** ask (**-5.4% ROI**). Our own model under-adjusts by +11.1pp, but **Kalshi's ask already prices in the star's absence** (even within 60 min after injury timestamp: 44.7% hit vs 43.5% ask, -1.8% ROI after fees).
   - **M4a (NHL confirmed starter/backup goalie shock):** **BLOCKED_DATA_GAP (HIGH confidence)** — `data/lineups.db` `dfo_lines` stopped capturing after `2026-12-11` and captured at `02:00–04:04 UTC` (post-puck-drop for 44/55 matched Dec 1–11 NHL games; only 11 pre-tip).
   - **M4b (Strictly pre-tip NHL Rested vs B2B opponent):** **INCONCLUSIVE / SMALL-N FORWARD-TESTABLE LEAD (LOW confidence — NOT a 95% lock)** — on `ask ∈ [0.30, 0.70]`, `n=36` markets (**18 games**, 11 dates) hit **77.8%** vs **50.9%** ask (**+47.1% ROI**, `gCI [+13.3%, +80.6%]`, `dCI [+26.5%, +75.3%]`). In `[0.35, 0.65]`, `n=28` (**17 games**) hit **71.4%** vs **50.1%** ask (**+37.1% ROI**, `gCI [-4.5%, +73.6%]` crosses 0). Because `n_games = 17–18` is tiny, NBA B2B was flat (+2.1% ROI), and multi-sport `rest_diff >= 2` was negative (-9.5% ROI), this is **not** promotable now — it is preregistered strictly paper-only in `PREREG.md` + `score.py` starting Dec 24, 2026 PT (`N >= 100` NHL games required).

---

## Summary Verdict Table

| Mechanism / Audit | Ask Band | n (Games / Dates) | Hit Rate | Mean Ask | Mean P | Cal Gap | Post-Fee ROI | Game 95% CI | Date 95% CI | Verdict | Confidence |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---|
| **Step 1: Raw `model_p >= 0.85` (FT)** | 0.35–0.65 | 142 (101 / 18) | 54.2% | 58.6% | 88.3% | -34.0pp | **-10.5%** | [-26.4%, +6.1%] | [-24.5%, +4.0%] | **KILL** | High |
| **Step 1: Raw `model_p >= 0.90` (FT)** | 0.35–0.65 | 34 (27 / 13) | 50.0% | 58.8% | 92.9% | -42.9pp | **-17.8%** | [-49.1%, +17.6%] | [-47.3%, +13.2%] | **KILL** | High |
| **Step 1: Calibrated `cal_p >= 0.85` (FT)** | 0.35–0.65 | 56 (43 / 16) | 51.8% | 59.4% | 90.4% | -38.6pp | **-15.7%** | [-41.3%, +10.7%] | [-43.0%, +14.0%] | **KILL** | High |
| **Step 1: QTL 4-Sport `model_p >= 0.85`** | 0.35–0.65 | 111 (79 / 18) | 57.7% | 58.4% | 87.7% | -30.0pp | **-4.5%** | [-24.0%, +13.4%] | [-20.2%, +12.3%] | **KILL** | High |
| **Step 1: Multi-season NBA Raw `>= 0.75`** | 0.35–0.65 | 1,917 (730 / 396) | 53.9% | 55.2% | 79.0% | -25.1pp | **-5.8%** | [-10.1%, -1.9%] | [-9.6%, -1.7%] | **KILL** | High |
| **M1: Stale Kalshi vs DK (`gap >= +5pp`)** | 0.35–0.65 | 531 (315 / 18) | 35.2% | 43.9% | 50.8% | -15.6pp | **-23.3%** | [-33.3%, -12.0%] | [-33.8%, -13.4%] | **KILL** | High |
| **M2: Broken Ladder Monotonicity (Liq.)** | 0.35–0.65 | 103 (24 / 8) | 28.2% | 47.9% | 30.7% | -2.6pp | **-43.6%** | [-56.2%, -21.2%] | [-51.8%, +15.1%] | **KILL** | High |
| **M2: Broken Ladder Convexity (`>= 5¢`)** | 0.35–0.65 | 428 (88 / 16) | 33.2% | 41.5% | 54.8% | -21.6pp | **-23.8%** | [-33.4%, -12.0%] | [-34.2%, +1.4%] | **KILL** | High |
| **M3: NBA Top-2 Star Out Teammate YES** | 0.35–0.65 | 300 (59 / 14) | 43.7% | 44.2% | 32.6% | +11.1pp | **-5.4%** | [-20.7%, +8.3%] | [-15.8%, +8.0%] | **KILL** | Mod-High |
| **M4a: NHL Confirmed Goalie Shock** | 0.35–0.65 | 11 pre-tip games | — | — | — | — | — | — | — | **BLOCKED_DATA_GAP** | High |
| **M4b: NHL Rested vs Opp B2B** | 0.35–0.65 | 28 (17 / 11) | 71.4% | 50.1% | — | — | **+37.1%** | [-4.5%, +73.6%] | [+1.1%, +72.7%] | **INCONCLUSIVE (PREREG)** | Low |
| **M4b: NHL Rested vs Opp B2B** | 0.30–0.70 | 36 (18 / 11) | 77.8% | 50.9% | — | — | **+47.1%** | [+13.3%, +80.6%] | [+26.5%, +75.3%] | **INCONCLUSIVE (PREREG)** | Low |

---

## Step 1 — Detailed Empirical Audit of Raw `model_p` vs Calibrated `cal_p` Gaps

### 1A. `research/forward_tracker/log.jsonl` + `results.jsonl`
- Loaded **193,453** pre-tip settled rows (0 corrupt lines, 0 post-tip rows) -> **28,262** unique `(ticker, side)` latest pre-tip markets across 19 dates (Dec 2026). Note: 59 `side=="no"` rows exhibited a legacy orientation anomaly (`ask > 0.70` with `model_p < 0.50`), which does not affect `p >= 0.75` thresholds.

#### Ask Band `[0.35, 0.65]` — Raw `model_p` vs Calibrated `cal_p`
| Probability Filter | Type | n | Games | Dates | Hit | Mean Ask | Mean P | Cal Gap | Hit - Ask | EV/Contract | ROI on Cost | Game 95% CI | Date 95% CI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| All in band | raw | 1,730 | 658 | 18 | 56.6% | 57.4% | 76.2% | -19.5pp | -0.7pp | -2.73¢ | -4.6% | [-10.2%, +0.7%] | [-8.9%, +0.1%] |
| `>= 0.75` | raw | 826 | 420 | 18 | 55.3% | 57.7% | 80.5% | -25.2pp | -2.3pp | -4.34¢ | -7.3% | [-14.7%, +0.5%] | [-14.2%, +0.8%] |
| `>= 0.80` | raw | 378 | 234 | 18 | 55.8% | 58.3% | 84.4% | -28.6pp | -2.5pp | -4.47¢ | -7.4% | [-18.1%, +3.0%] | [-15.6%, +3.6%] |
| `>= 0.85` | raw | 142 | 101 | 18 | 54.2% | 58.6% | 88.3% | -34.0pp | -4.4pp | -6.39¢ | -10.5% | [-26.4%, +6.1%] | [-24.5%, +4.0%] |
| `>= 0.90` | raw | 34 | 27 | 13 | 50.0% | 58.8% | 92.9% | -42.9pp | -8.8pp | -10.82¢ | -17.8% | [-49.1%, +17.6%] | [-47.3%, +13.2%] |
| `>= 0.95` | raw | 5 | 3 | 3 | 20.0% | 56.8% | 96.4% | -76.4pp | -36.8pp | -38.80¢ | -66.0% | [-100.0%, +96.1%] | [-100.0%, +96.1%] |
| `>= 0.75` | cal_p | 493 | 273 | 18 | 55.4% | 58.0% | 81.2% | -25.9pp | -2.6pp | -4.64¢ | -7.7% | [-17.3%, +2.1%] | [-15.9%, +2.3%] |
| `>= 0.80` | cal_p | 195 | 139 | 18 | 53.8% | 59.1% | 85.3% | -31.5pp | -5.2pp | -7.21¢ | -11.8% | [-26.1%, +2.3%] | [-23.6%, +3.5%] |
| `>= 0.85` | cal_p | 56 | 43 | 16 | 51.8% | 59.4% | 90.4% | -38.6pp | -7.6pp | -9.64¢ | -15.7% | [-41.3%, +10.7%] | [-43.0%, +14.0%] |
| `>= 0.90` | cal_p | 31 | 24 | 13 | 48.4% | 58.4% | 92.3% | -43.9pp | -10.0pp | -12.03¢ | -19.9% | [-51.5%, +16.9%] | [-55.2%, +17.1%] |
| `>= 0.95` | cal_p | 5 | 3 | 3 | 20.0% | 56.8% | 98.2% | -78.2pp | -36.8pp | -38.80¢ | -66.0% | [-100.0%, +96.1%] | [-100.0%, +96.1%] |

- **Ask Band `[0.35, 0.70]`:** Identical monotonic collapse — raw `model_p >= 0.85` (`n=259, 164g`) hits **59.5%** vs **63.0%** ask (**-8.5% ROI**); `>= 0.90` (`n=75, 57g`) hits **53.3%** vs **64.0%** ask (**-19.2% ROI**, `dCI [-39.8%, -0.3%]`); `>= 0.95` (`n=15, 8g`) hits **46.7%** (**-29.9% ROI**). `cal_p >= 0.90` (`n=68, 51g`) hits **51.5%** (**-21.9% ROI**).
- **Ask Band `[0.65, 0.80]` (comparison):** `model_p >= 0.85` (`n=858, 502g`) hits **72.8%** vs **75.4%** ask (**-5.9% ROI**, `gCI [-10.5%, -1.2%]`); `>= 0.90` (`n=257, 193g`) hits **69.3%** vs **75.2%** ask (**-10.3% ROI**, `gCI [-19.3%, -1.5%]`).
- **CoS-058 Stratified Multiplicity Audit (`m = 57` cells across `sport × market × side × ask_band × gap_band`):** **0 / 57 cells pass BH or Holm (`q < 0.05`).** Best cell (`nba/player_threes/no`, `gap_15_25`, `n=12`) has `game_q_bh = 0.972`, `game_p_holm = 1.000`, `date_q_bh = 0.171`.

### 1B. 4-Sport `quote_time_log` (438 Snapshots, 2,046,726 Graded Rows, 86,263 Unique Markets)
- Graded via `results.jsonl` (28,327 tickers) + `game_lines.db` `game_results` (1,395 Dec 2026 final scores across NBA/NHL/NFL/NCAAB).
- `[0.35, 0.65]` baseline (`n=11,460, 772g`): hit **48.8%**, ask **49.8%**, ROI **-5.8%** (`gCI [-6.4%, -5.3%]`).
- `[0.35, 0.65]` `model_p >= 0.85` (`n=111, 79g`): hit **57.7%**, ask **58.4%**, p **87.7%** (`cal_gap = -30.0pp`), ROI **-4.5%** (`gCI [-24.0%, +13.4%]`).
- `[0.35, 0.70]` `model_p >= 0.90` (`n=49, 42g`): hit **57.1%**, ask **64.7%**, p **92.5%** (`cal_gap = -35.3pp`), ROI **-14.3%**.

### 1C. Placed Legs in `data/real_kalshi_combos.jsonl` (CoS-058)
- 1,679 records -> **2,828** graded leg instances (**1,627** unique `(ticker, side)` across 253 games, 5 dates).
- Placed legs are overwhelmingly high-chalk (`q50 ask = 0.85`, `q75 = 0.90`, `q95 = 0.94`).
- Only **54** unique legs (37 games, 3 dates) had `ask ∈ [0.35, 0.70]`: hit **70.4%**, ask **59.8%**, `model_p = 78.3%` (`cal_gap = -8.0pp`), ROI **+13.8%** (`gCI [-5.3%, +34.4%]`, `dCI [-30.1%, +16.0%]` — crosses 0 on both clusters). Only **5** had `model_p >= 0.85` (4/5, `gCI [-62.0%, +72.4%]`), and **0** had `cal_p >= 0.85`.

### 1D. Multi-Season OOS & `master.db` (Read-Only)
- **`fbq015_legs.parquet` (196,476 legs, 2023–26):** In `ask ∈ [0.35, 0.65]` (`n=186,679`), **0 legs** have no-vig `fair >= 0.75` or `fair - ask >= +0.05`. Real multi-season book consensus never exhibits 30–40pp unpriced locks.
- **`fs_nba_base.parquet` (73,943 NBA player-prop rows, 2023–26):** Strictly prior-only Normal tail model vs book close `nv_over ∈ [0.35, 0.65]`: `raw_p >= 0.75` (`n=1,917, 730g, 396d`) hits **53.9%** vs **55.2%** close (`cal_gap = -25.1pp`, ROI **-5.8%**, `gCI [-10.1%, -1.9%]`); `raw_p >= 0.80` (`n=578`) hits **53.1%** vs **54.4%** (ROI **-5.9%**). Multi-season OOS reproduces the exact same raw-model overconfidence failure.
- **`master.db` `forecasts` (16,435 pre-tip graded rows in `[0.35, 0.65]`):** Baseline hits **47.3%** vs **48.9%** `nv_prob` (ROI **-7.0%**). Only `n=16` rows (`12g, 8d`) had `prob >= 0.80` (hit **75.0%** vs **52.7%** `nv_prob`, still `-9.9pp` undercalibrated), and in `master.db` settled Kalshi `pick_log` (`n=19,115` in `[0.30, 0.80]`), `model_prob >= 0.80` (`n=11`) hit **54.5%** (**-15.5% ROI**) and `blended_prob >= 0.75` (`n=24`) hit **54.2%** (**-20.9% ROI**).

### 1E. Existing Conformal / Uncertainty / News Gates (CoS-058)
- **`forward_tracker` gates (`ask ∈ [0.35, 0.70]`):**
  - `cal_n >= 200`: `model_p >= 0.85` (`n=229`) hits **57.2%** (**-11.8% ROI**); `cal_p >= 0.85` (`n=116`) hits **56.0%** (**-15.2% ROI**).
  - Tight bid-ask `spread <= 0.03`: `model_p >= 0.85` (`n=227`) hits **60.4%** (**-7.1% ROI**); `cal_p >= 0.85` (`n=95`) hits **58.9%** (**-11.1% ROI**).
  - `injury == "Not listed"` at `model_p >= 0.80` (`n=75, 41g, 13d`): hits **74.7%** vs **65.1%** ask (**+11.2% ROI**, `gCI [-4.9%, +26.4%]`, `dCI [-0.6%, +26.9%]`) — fails significance on both clusters and is still `-9.2pp` undercalibrated (74.7% vs 83.8%), not an 80–95% lock.
- **`quote_time_log` freshness/unsaturation gate (`model_age_min <= 60 & not saturated & not capped`):** `model_p >= 0.85` (`n=139`) hits **56.8%** (**-12.3% ROI** vs -5.9% unfiltered).
- **Existing conformal research on disk:** `FBQ-312` = **NO EDGE** (0 EDGE, 0 DEPLOYABLE FIX); `FBQ-313` & `FBQ-314` = **0 DEPLOYABLE FIX** cells. **Conclusion:** No existing conformal/uncertainty/news gate isolates 80–95% locks on 0.35–0.70 asks.

---

## Step 2 — Four Strictly Pre-Tip Causal Mechanisms in `[0.35, 0.65]` (and `[0.30, 0.70]`)

### (M1) Stale Kalshi Quote vs Live-Timestamped DraftKings Consensus — **KILL (HIGH CONFIDENCE)**
- Matched **129,190** pre-tip Kalshi game-line snapshots (**6,186** unique markets: NCAAB 4,046, NHL 930, NBA 918, NFL 292; ML 2,890, Total 1,796, Spread 1,500) to `game_lines.db` DraftKings quotes with strict causality (`dk.fetched_at <= kalshi.snapshot_ts_utc < tip_utc`, median DK freshness `0.2 min`).
- Baseline `[0.35, 0.65]` (`n=4,575, 738g`): hit **49.8%**, ask **50.4%**, `p_dk = 49.9%`, ROI **-4.9%**.
- First-trigger `p_dk_live - kalshi_ask` inside `[0.35, 0.65]`:
  - `gap >= +0.05` (`n=531, 315g, 18d`): hit **35.2%**, ask **43.9%**, `p_dk = 50.8%`, **ROI = -23.3%** (`gCI [-33.3%, -12.0%]`, `dCI [-33.8%, -13.4%]`, `g_qBH = 1.0`). `mean_gap_live = +0.0688` vs `mean_gap_close = +0.0604` (gap barely shrinks!).
  - `gap >= +0.08` (`n=228, 155g, 17d`): hit **34.2%**, ask **41.7%**, **ROI = -21.7%** (`gCI [-38.8%, -4.6%]`).
  - `gap >= +0.10` (`n=99, 67g, 15d`): hit **34.3%**, ask **40.2%**, **ROI = -18.5%** (`gCI [-42.7%, +8.6%]`).
  - `gap >= +0.15` (`n=8, 6g, 2d`): hit **50.0%** (4/8), `gCI [-100%, +101%]` (underpowered noise).
- **Diagnosis:** DraftKings is a soft retail book; when DK prices a team 5–10pp higher than Kalshi's order book, **Kalshi is right and DK is stale/shaded**, causing severe adverse selection (-23.3% ROI). Note also: `odds_hist.db` `prop_lines` has **0 Dec 2026 overlap** (ends Apr 2026 NBA, Oct 2026 NHL, Jan 2026 NFL).

### (M2) Broken Kalshi Alt-Line Ladders (Monotonicity & Convexity) — **KILL (HIGH CONFIDENCE)**
- Scanned all 438 pregame snapshots in `quote_time_log`:
  - Intra-strike arbitrage (`yes_ask + no_ask + fees < 1.0`): **0 snapshots / 0 unique tickers**.
  - Strict monotonicity violations (`ask ∈ [0.35, 0.65]`, `n=128, 26g, 9d`): hit **27.3%**, ask **47.6%**, **ROI = -44.8%** (`gCI [-55.4%, -27.0%]`). Filtering to liquid neighbors (`neighbor_ask <= 0.94`, `n=103, 24g, 8d`): hit **28.2%**, ask **47.9%**, **ROI = -43.6%** (`gCI [-56.2%, -21.2%]`).
  - Adjacent-rung convexity cliffs (`interp_ask - ask >= 0.05`, `ask ∈ [0.35, 0.65]`, `n=428, 88g, 16d`): hit **33.2%**, ask **41.5%**, **ROI = -23.8%** (`gCI [-33.4%, -12.0%]`); `>= 0.10` (`n=145, 32g, 9d`): hit **26.2%**, ask **46.4%**, **ROI = -45.9%**.
- **Diagnosis:** Thin Kalshi alt-ladder books produce wide-spread ask jumps on harder/illiquid rungs, and linear interpolation over convex tail survival curves overestimates middle rungs. Buying apparent ladder "cliffs" loses -24% to -46% ROI.

### (M3) NBA Strictly Pre-Tip Injury / Usage-Redistribution Shock — **KILL / NO EDGE (MODERATE-HIGH CONFIDENCE)**
- Built strictly prior-only (`shift(1)`, rolling 10-game) team top-2 usage/minutes ranks from 299 `nba_v2/box/*.json` games and joined to 139 `nba_v2/injuries/2026-12-*.json` snapshots (skipping corrupt `2026-12-20.json`), enforcing `injury_ts < tip_utc`. Identified **71** team-game top-2 star-out shocks.
- Active teammates' `YES` props (`PTS, REB, AST, 3PT`) in `ask ∈ [0.35, 0.65]`:
  - **Star Out (`n=300, 59g, 14d`):** hit **43.7%**, ask **44.2%**, `model_p = 32.6%` (`cal_gap = +11.1pp`), **ROI = -5.4%** (`gCI [-20.7%, +8.3%]`, `dCI [-15.8%, +8.0%]`).
  - **No Star Out baseline (`n=265, 71g, 15d`):** hit **41.9%**, ask **45.2%**, **ROI = -11.3%**.
  - **Staleness timing split (`[0.35, 0.65]`):**
    - `before_inj_ts` (`n=169, 23g`): hit **32.5%**, ask **45.1%**, **ROI = -30.9%**.
    - `within_60m_after_inj` (`n=161, 34g`): hit **44.7%**, ask **43.5%**, **ROI = -1.8%** (`gCI [-25.1%, +18.8%]`).
    - `gt_60m_after_inj` (`n=330, 49g`): hit **43.3%**, ask **44.0%**, **ROI = -5.9%**.
- **Diagnosis:** Our model under-prices star-out teammates by ~11pp (a real model-feature gap worth fixing), **but Kalshi's market ask already prices in the star-out shock** even within 60 minutes of the ESPN injury snapshot. Fees erase the tiny +1.2pp raw edge.

### (M4) Confirmed Lineup / Goalie / Rest-Edge Shock — **BLOCKED_DATA_GAP (Goalie) / INCONCLUSIVE SMALL-N LEAD (NHL B2B Rest)**
- **M4a (NHL Confirmed Goalie Shock):** **BLOCKED_DATA_GAP (HIGH confidence).** `data/lineups.db` `dfo_lines` stopped capturing after `2026-12-11` and logged at `02:00–04:04 UTC` next day (post-puck-drop for **44** of 55 matched Dec 1–11 NHL games; only **11** games had pre-tip DFO rows, and 0 games Dec 12–23). We refuse to leak post-hoc box-score goalies.
- **M4b (Strictly Pre-Tip B2B / Rest-Edge from `game_lines.db` schedule, 4,355 matched game lines):**
  - `opp_b2b_nhl` in `[0.35, 0.65]`: `n=28` (**17 games**, 11 dates), hit **71.4%**, ask **50.1%**, **ROI = +37.1%**, `gCI [-4.5%, +73.6%]` (crosses 0), `dCI [+1.1%, +72.7%]`.
  - `opp_b2b_nhl` in `[0.30, 0.70]`: `n=36` (**18 games**, 11 dates), hit **77.8%**, ask **50.9%**, **ROI = +47.1%**, `gCI [+13.3%, +80.6%]`, `dCI [+26.5%, +75.3%]`.
  - `opp_b2b_nba` in `[0.35, 0.65]`: `n=18` (9 games), hit **55.6%**, ask **52.4%**, **ROI = +2.1%** (`gCI [-58.3%, +60.3%]`).
  - `rest_diff >= 2` all sports in `[0.35, 0.65]`: `n=216` (88 games), hit **47.2%**, ask **50.2%**, **ROI = -9.5%**.
- **Verdict:** **INCONCLUSIVE (LOW confidence).** 18 NHL games is far too small to promote, and even if real, NHL B2B fatigue/backup-goalie edge is typically +5–8pp (not a 95% lock). Preregistered strictly paper-only in `PREREG.md` + `score.py`.

---

## Exact Data & Engineering Prerequisites to Build a Real Hidden Lock Detector

If we want genuine **high-hit-rate, positive-EV mispricings in the 35%–65% ask band**, we cannot get them by thresholding uncalibrated `model_p`. We need **true information latency / sharp-market feeds** currently missing from the box:
1. **Sharp-book consensus feed (Pinnacle / Circa / Bookmaker) timestamped at <= 60s cadence** alongside Kalshi quotes (replacing soft DraftKings for M1).
2. **Pre-tip NHL confirmed starting goalie & NBA starting-lineup / late-scratch feed** (sub-5-minute polling from Daily Faceoff / Rotowire / NBA official injury PDFs with exact `captured_at < tip_utc` timestamps, fixing the Dec 11 `lineups.db` stall and post-tip capture bug).
3. **Sub-minute Kalshi quote + top-of-book depth capture around news events** (30-minute snapshot cadence in `quote_time_log` misses the 1–5 minute window where Kalshi quotes are genuinely stale after breaking scratch/goalie news).
4. **Market-anchored probability calibration** (shrinking raw `model_p` toward `ask` unless a verified causal shock flag is present) to permanently kill `cal_gap = -30pp to -76pp` false locks.
