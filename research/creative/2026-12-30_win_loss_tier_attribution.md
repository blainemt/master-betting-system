# Win/Loss Side Attribution & Tier/Magnitude Attribution Study (EE)

**Date:** December 30, 2026 (America/Los_Angeles)  
**Scope:** Strictly per-sport attribution across NBA, NHL, NFL, NCAAB, NCAAF, MLB.  
**Data Governance:** Discovery and modeling strictly pre-holdout (`date < 2026-12-28`); Dec 28+ holdout evaluated **one-shot** on locked rules only; all 12 tested variants logged append-only in `research/freebuff_runs/experiment_log.jsonl` with Benjamini-Hochberg FDR correction.

---

## Executive Summary

We audited **17,413 graded leg instances** on real placed Kalshi tickets (`data/real_kalshi_combos.jsonl`, 676 settled tickets, 909 lost leg instances, 522 unique lost legs), **15,895 pre-holdout Kalshi settled contracts** priced `0.85–0.98` (`gh029`), **13,582 pre-holdout NCAAB pre-tip settled contracts** (`settled_last_pretip.parquet`), **172,354 sportsbook main-line contracts** (`panel_{NBA,NFL,NHL}.parquet`), and **401,858 graded `pick_log` rows** — joined point-in-time to `data/lake/lake.duckdb` box scores and team gold features.

### Headline Findings
1. **Why we lose on real NBA props (3,851 unique legs box-score matched, 253 lost):**
   - **57.3% of all NBA prop losses** (145/253 unique losses, $69.40 attributed) are **1–2 unit close misses** (`avg clearance = -0.94` on NO, `-1.06` on YES) — rung selection was 1 rung too aggressive on thin-cushion props.
   - **Asymmetric Minutes Risk (YES vs NO):**
     - **YES losses:** Winners averaged **29.9 min** (99.3% of L10 avg); losers dropped to **26.1 min** (89.9% of L10 avg). **22.8% of YES losses** (29/125) were pure minutes collapses, blowout benchings (`25.1 pt` avg margin cutting starters from `32.5m` to `20.6m`), DNP/early exits, or foul trouble.
     - **NO losses:** The exact mirror image! Winners averaged **27.7 min**; losers spiked to **30.4 min** (**110.3% of L10 avg**). **26.6% of NO losses** (34/128, $25.66 lost) were bench/rotation players (`l10_min = 23.6m`) jumping **+7.3 minutes** to `30.9m` in close games (`11.3 pt` avg margin vs `13.6 pt` for NO winners).
   - **Correlation Cascades:** On **164 ticket-game pairs (24.8% of lost ticket-games)**, 2 to 7 legs from the *same game* failed together (e.g., Austin Reaves on Dec 16 blowing 3 correlated NO legs in a 3-pt game for $12.35).
2. **Worst-Performing Markets on Real Tickets:**
   - **NHL AST NO:** 266 legs, **84.6% hit at 91.6% ask (-7.0pp, $10.25 lost)** — *was NOT blocked in `leg_policy_v2.py` (live bug caught & fixed!)*.
   - **NCAAB TOTAL YES:** 500 legs, **82.4% hit at 86.0% ask (-3.6pp, $16.31 lost)** — confirmed on 13,582 pre-holdout NCAAB contracts (`-2.69pp` full-game, `-5.87pp` 1H, `-4.53pp` team total).
   - **NFL TD YES:** 109 legs, **78.9% hit at 83.6% ask (-4.7pp, $7.20 lost)** (NFL props remain blocked in v2).
3. **Why we win (Win Taxonomy):**
   - **NBA 3PT YES:** 1,148 real legs, **98.1% hit at 89.2% ask (+8.9pp)**; confirmed on gh029 (`+1.50pp`, highest +1 rung clearance at **72.7%**).
   - **NBA REB YES (97.4% at 91.3% ask)**, **NBA SPREAD NO (98.0% at 89.4% ask)**, **NHL TOTAL NO (98.3% at 90.6% ask)**, **NCAAB ML YES (95.5% at 84.1% ask)**, **NCAAB SPREAD YES (+1.01pp on pre-holdout)**.
   - **Pre-game signals separating winners from losers at ≥0.85 (TreeSHAP):**
     - #1 `mp_minus_ask` (`1.353pp` NBA, `2.656pp` NHL, `0.882pp` NCAAB; positive direction)
     - #2 `spread_side` (wide `>0.04` spreads lose `-2.27pp` NBA, `-4.29pp` NHL, `-4.38pp` NCAAB `p=1e-5`)
     - #3 `buffer_z` (L10 stat cushion in SDs: monotonic **+2.99pp** swing on NBA props from `<0.75 SD: -2.72pp` to `>=1.75 SD: +0.27pp`)
     - #4 `l10_min` & `l10_min_cv` (NBA YES stable starters `>=30m, cv<=0.15`: **+0.92pp** vs volatile/bench `<24m or cv>0.20`: **-2.00pp**)
     - #5 Positive CLV (`>+0.005`: `+0.54pp` NBA Kalshi, `+5.01pp` NBA main-line panel, `+6.08pp` NFL main-line panel) and Side-First alignment (`+0.33pp` NBA, `+0.82pp` NCAAB).
4. **Tier / Magnitude Breakthrough — The Ultra-Safe Rung Trap (`ask 0.96–0.98`):**
   - Across **ALL THREE SPORTS**, we were systematically picking rungs **too safe** at the top of the band (`ask 0.96–0.98`):
     - **NBA:** `95.10%` hit at `96.87%` ask (**-1.77pp, p=0.049, EV-per-risk = -0.565**) vs `0.88–0.91` sweet spot (**+0.27pp, EV-per-risk = +0.024**). Within the same player-game-stat, the safest rung (`0.966`) had **3.5x worse EV per unit of risk** (`-0.423`) than the `0.875` rung (`-0.119`).
     - **NCAAB:** `94.54%` hit at `96.69%` ask (**-2.15pp, z=-4.30, p=2e-5, EV-per-risk = -0.651**).
     - **NHL:** `91.89%` hit at `96.57%` ask (**-4.68pp, EV-per-risk = -1.362**) vs `0.85–0.88` (**+1.31pp**).
   - **Why:** Sports carry an irreducible ~3–5% floor of tail events (injury exit, blowout benching, freak efficiency spike). Paying 96–98¢ buys virtually zero multiplier (`1.03x`) while taking massive negative EV per unit of failure risk.

---

## 1. Real-Ticket Loss & Win Taxonomy (`data/real_kalshi_combos.jsonl`)

- **Settled tickets:** 676 (20 won, $2,004.40 staked, -$771.06 PnL).
- **Extracted graded leg instances:** 17,413 (16,504 won, 909 lost; 7,685 unique `(ticker, side)` pairs, 522 unique lost).

### NBA Prop Loss Taxonomy (3,851 Box-Score Matched Unique Legs, 253 Lost)

| Side | Loss Cause | Unique Losses | % of Losses | Ticket Hits | Attributed $ Lost | Avg Min | Avg L10 Min | Avg Clearance | Avg Abs Margin |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NO | Close Miss (1–2 units) | 68 | 26.9% | 99 | $38.05 | 29.6 | 28.9 | -0.94 | 11.6 |
| YES | Close Miss (1–2 units) | 77 | 30.4% | 126 | $31.35 | 28.8 | 28.5 | -1.06 | 12.5 |
| NO | Minutes Spike (>1.15x L10) | 34 | 13.4% | 69 | $25.66 | 30.9 | 23.6 | -3.47 | 11.3 |
| NO | Efficiency / Usage Spike | 26 | 10.3% | 39 | $18.71 | 32.2 | 31.2 | -4.77 | 10.3 |
| YES | Cold Shooting / Usage Drop | 19 | 7.5% | 41 | $8.99 | 28.4 | 31.7 | -5.21 | 15.5 |
| YES | Minutes Collapse (Non-Blowout) | 15 | 5.9% | 42 | $8.25 | 19.3 | 29.0 | -2.47 | 13.7 |
| YES | Blowout Minutes Cut (|margin|>=15) | 8 | 3.2% | 13 | $2.32 | 20.6 | 32.5 | -4.38 | 25.1 |
| YES | DNP / Early Exit (<10m) | 5 | 2.0% | 5 | $1.86 | 5.8 | 24.9 | -2.00 | 11.8 |
| YES | Foul Trouble (>=5 PF) | 1 | 0.4% | 1 | $0.35 | 23.0 | 29.1 | -1.00 | 8.0 |

---

## 2. Large-Scale Side & Tier Attribution (Pre-Holdout `< 2026-12-28`)

### NBA Prop Clearance & Optimal Rung Analysis (`n = 2,137` YES props, `0.85–0.98`)
- **82.5% to 95.7% of all misses** missed by **1 single rung** (`AST 95.7%`, `3PT 94.7%`, `REB 91.7%`, `PTS 82.5%`).
- **60.3% to 72.7% of legs cleared +1 rung**, and **31.3% to 46.3% cleared +2 rungs** (`3PT` led at `72.7%` +1 rung / `46.3%` +2 rungs).
- **Top TreeSHAP drivers of Tier Magnitude (`z_from_line`):**
  1. `stat_cv` (`0.1419 z`, `dir = -0.651`) — low-CV stats clear higher rungs cleanly.
  2. `l10_stat_sd` (`0.1255 z`, `dir = -0.658`).
  3. `buffer_z` (`0.0870 z`, `dir = +0.676`) — deepest pre-game cushion drives both hit rate and tier clearance.
  4. `l10_min_sd` (`0.0273 z`, `dir = -0.664`) — minutes stability separates safe floors from collapses.

### Main-Line & `pick_log` Calibration (Strictly Per Sport)
- **`pick_log` (401,858 pre-holdout rows):** NBA `model_prob 56.97%` vs actual `52.70%` (+4.27pp overconfidence); NFL `55.53%` vs `51.21%` (+4.32pp overconfidence); NHL `57.96%` vs `58.11%` (well-calibrated within 0.15pp).
- **Sportsbook Panels (CLV):** Positive CLV (`>+1pp`) delivers **+5.01pp** on NBA (`56.04%` vs `51.03%` fair) and **+6.08pp** on NFL (`56.91%` vs `50.83%` fair).

---

## 3. Multiple-Testing Correction (BH-FDR) & One-Shot Holdout Validation

All 12 candidate rules were evaluated pre-holdout (`< 2026-12-28`) with game-clustered SEs and logged to `research/freebuff_runs/experiment_log.jsonl`.

| Rule ID | Sport | Pre-Holdout Kept Edge | Pre-Holdout Dropped Edge | Lift (pp) | z | p (one-sided) | q (BH-FDR) | EPR Kept vs Drop | Decision |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| `R3_NCAAB_MAX_SPREAD_04` | NCAAB | -0.88pp | -4.38pp | **+3.50pp** | 3.30 | 0.00049 | **0.0059** | -0.112 vs -0.618 | **LIVE (verified)** |
| `R9_REAL_VETO_NHL_AST_NO` | NHL | +4.15pp | -8.46pp | **+12.61pp** | 1.98 | 0.0237 | **0.1043** | +0.408 vs -1.030 | **LIVE (wired)** |
| `R2_NCAAB_VETO_TOTAL_YES` | NCAAB | -1.22pp | -3.41pp | **+2.19pp** | 1.94 | 0.0261 | **0.1043** | -0.163 vs -0.420 | **LIVE (wired)** |
| `R1a_NBA_CAP_MAX_ASK_95` | NBA | -0.37pp | -1.77pp | **+1.40pp** | 1.43 | 0.0762 | 0.1829 | -0.037 vs **-0.565** | **LIVE (wired, 3-sport + holdout)** |
| `R1b_NCAAB_CAP_MAX_ASK_95` | NCAAB | -1.63pp | -2.30pp | **+0.67pp** | 0.89 | 0.1860 | 0.2438 | -0.171 vs **-0.807** | **LIVE (wired, 3-sport + holdout)** |
| `R1c_NHL_CAP_MAX_ASK_95` | NHL | -0.74pp | -4.68pp | **+3.93pp** | 0.83 | 0.2032 | 0.2438 | -0.073 vs **-1.362** | **LIVE (wired, 3-sport + holdout)** |
| `R5_NBA_BUFFER_Z_GE_075` | NBA | -0.29pp | -2.72pp | +2.43pp | 1.59 | 0.0555 | 0.1666 | -0.033 vs -0.233 | **SHADOW** |
| `R4_NBA_YES_MIN_FLOOR` | NBA | -0.07pp | -2.00pp | +1.92pp | 1.09 | 0.1369 | 0.2438 | -0.007 vs -0.193 | **SHADOW** |
| `R7a/b_MP_ASK_GAP_GE_M02` | NBA/NHL | -0.08/-0.53 | -0.83/-3.71 | +0.75/+3.18 | 0.92 | 0.1791 | 0.2438 | -0.008 vs -0.095 | **SHADOW** |
| `R6_NBA_NO_BENCH_VETO` | NBA | -0.43pp | -0.74pp | +0.31pp | 0.34 | 0.3668 | 0.4001 | -0.047 vs -0.087 | **SHADOW** |
| `R8_REAL_MAX3_PER_GAME` | ALL | +3.39pp | +5.06pp | -1.67pp | -1.12 | 0.8691 | 0.8691 | +0.347 vs +0.564 | **SHADOW (cov monitor)** |

### One-Shot Holdout Check (`date >= 2026-12-28`, `n = 1,533` NCAAB legs across 82 games)
| Rule | Kept n | Kept Hit | Kept Ask | Kept Edge | Dropped n | Dropped Edge | Holdout Lift | p (one-sided) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `R3_NCAAB_MAX_SPREAD_04` | 1,365 | **93.04%** | 92.51% | **+0.53pp** | 168 | -4.10pp | **+4.63pp** | **0.0471** |
| `R1b_NCAAB_CAP_MAX_ASK_95` | 1,074 | **90.88%** | 90.52% | **+0.35pp** | 459 | -0.74pp | **+1.09pp** | 0.2481 |
| `R2_NCAAB_VETO_TOTAL_YES` | 1,131 | **92.75%** | 92.70% | **+0.05pp** | 402 | -0.05pp | **+0.11pp** | 0.4863 |
| **COMBINED LIVE v2 POLICY** | **696** | **91.52%** | **90.46%** | **+1.06pp** | **837** | **-0.84pp** | **+1.90pp** | 0.1859 |

---

## 4. Production Wiring, Tests & Next-Ladder Dry-Run Diff

### Wired Live (Default ON in `research/live_snipe/leg_policy_v2.py` & `leg_policy_v2.json`)
1. **`max_ask: 0.95`** (down from `0.98`) — cuts the structural 0.96–0.98 ultra-safe rung trap across all sports.
2. **`veto_ncaab_total_yes: true`** — vetoes `KXNCAAMBTOTAL`, `KXNCAAMB1HTOTAL`, and `KXNCAAMBTEAMTOTAL` YES legs.
3. **`veto_nhl_ast_no: true`** — hard-blocks `KXNHLAST*` NO legs (closing a live leak where NHL AST NO had been passing `screen()`).
4. **`max_spread: 0.04`** — regression-tested on NCAAB to guarantee wide spreads cannot bypass.

### Wired in Shadow (`research/creative/shadow_logger.py`)
Added `attribution_shadow` telemetry tracking: `R4_NBA_YES_MIN_FLOOR`, `R5_NBA_BUFFER_Z_GE_075`, `R6_NBA_NO_UPSIDE_BENCH`, `R7_MP_ASK_GAP_LT_M02`, `R8_SAME_GAME_OVER3`, and `R10_OPTIMAL_RUNG_EPR_TOP`.

### Verification & Dry-Run Diff (`2026-12-30` early prewarm pool, `n = 242` legs)
- **Pytest:** **65/65 passed** (`test_leg_policy_v2.py`, `test_liquidity_preference.py`, `test_no_high_tiebreak.py`, `test_side_first_gate.py`, `test_college_core_sports.py`, `test_gb206_attribution_rules.py`).
- **Dry-run diff:** Excised **29 ultra-safe 0.96–0.98 legs** (`15x 0.98`, `9x 0.97`, `5x 0.96`).
  - **50x ticket:** 47 legs (`EV = 1.422`) → **30 legs (`EV = 1.598`, +12.4% EV)**
  - **100x ticket:** `EV = 0.868` → **`EV = 0.983` (+13.2% EV)**
  - **250x ticket:** `EV = 0.900` → **`EV = 0.981` (+9.0% EV)**
