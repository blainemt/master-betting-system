# CoS-052: Out-of-Sample Model Performance & Daily $1 Compounding Rollover Audit

**Date:** 2026-12-22 (America/Los_Angeles)  
**Script:** `research/model_researcher/cos052_rollover_audit_2026-12-22/audit_cos052.py` (seed `20261222`, `B=2000` game- and date-clustered bootstrap draws)  
**Structured Output:** `research/model_researcher/cos052_rollover_audit_2026-12-22/results.json` (strict JSON, 400 KB)

---

## 1. Blunt Bottom Line & Strongest Counterarguments

**Verdict: NO VERIFIED POSITIVE-EV DAILY $1 ALL-IN ROLLOVER EXISTS.**

1. **Every all-in rollover ($f = 1.0$) with true hit rate $p < 1$ has expected log-growth $E[\log(1 + R)] = -\infty$ (almost-sure ruin).** Even if a single-day ticket had $+2\%$ EV, staking 100% of bankroll daily guarantees eventual wipeout to $0.
2. **Empirically, the underlying legs are negative EV after Kalshi fees across every sport and every price band.** Across all **28,117** unique graded pre-tip Kalshi legs in `research/forward_tracker/log.jsonl` (Dec 3–22, 2026, 910 games, 19 slates):
   - Overall hit rate is **83.47%** vs mean ask **84.36%** (`hit - ask = -0.89 pp`), **post-fee ROI = -2.03%** (game-clustered 95% CI `[-2.79%, -1.33%]`, date-clustered 95% CI `[-2.66%, -1.39%]`).
   - **High-chalk `0.95+` legs (`n = 5,313`) are the worst-calibrated ask band:** empirical hit rate **94.80%** vs mean ask **97.21%** (`hit - ask = -2.40 pp`), post-fee ROI **-2.66%** (date CI `[-4.04%, -1.69%]`). Treating 95¢–99¢ Kalshi legs as "99% near-guaranteed" is empirically false.
3. **Kalshi RFQ combo pricing destroys chalk rollovers on contact.** Across **255** real combo fills in `data/real_kalshi_combos.jsonl`, filled all-in multiplier averages **60.14%** of posted leg-product multiplier (median **58.43%**, IQR `[41.00%, 81.57%]`; cross-checked against `slq012_fill_level.csv`, `n = 196`, mean **61.64%**, median **59.49%**). For 2- to 5-leg chalk tickets (`posted mult ~ 1.02x–1.15x`), even a conservative **11.9%–15.0% RFQ haircut** (`0.881x–0.850x`) pushes the effective multiplier **below 1.00x** (`0.899x–0.974x`)—meaning **you lose money even when every leg wins**.
4. **Even without RFQ markup (sequential single-leg CLOB rollover), no verified rule clears break-even with a non-degenerate positive CI:**
   - `top_ask_distinct_games` (`K=1..16`): **negative single-day ROI at every K** (`-3.3%` to `-26.8%`, optimal Kelly `f* = 0`).
   - `top_cal_p_distinct` (`K=1..16`): **negative single-day ROI at every K** (`-2.3%` to `-27.7%`, optimal Kelly `f* = 0`).
   - `top_model_p_distinct` went `19/19` (`100.0%`) at `K=1..3`, **but zero misses produces a degenerate bootstrap CI**. The exact Wilson 95% CI on `19/19` is `[83.18%, 100.00%]`, which easily includes the break-even hit rates (`98.3%`, `96.8%`, `94.7%`). One single miss in 19 slates drops `K=1` to `94.7%` (`-3.6%` ROI), and under RFQ combo pricing `K=2..3` is still **-9.0% / -6.9% ROI even at 19/19**.
5. **Actual placed/settled Kalshi tickets (`data/real_kalshi_combos.jsonl`, deduplicated to 476 unique tickets):** **11 wins / 476 (2.31%, Wilson CI `[1.30%, 4.09%]`)**, **$1,148.73 staked**, **$127.88 realized revenue** (including 3 pre-settlement cashouts), **-$1,020.85 net P&L**, **-88.87% ROI** (date CI `[-98.59%, -71.70%]`). Tickets with `50x+` multiplier went **0 / 364** (`-$905.72`).

**Explicit Confidence Levels:**
- **High:** All-in daily $1 rollover on Kalshi combos or high-chalk legs has negative expected growth and high near-term ruin probability; RFQ combo markup makes low-multiplier chalk combos structurally unplayable; `0.95+` ask legs are overconfident on average (`94.80%` vs `97.21%` ask).
- **Moderate:** Specific sub-segments such as `nhl|player_points|no|0.80-0.85` (`+5.29%` ROI, `n=356`) may retain modest single-leg edge, though multiple testing across ~80 cells requires forward confirmation.
- **Low:** True out-of-sample EV of `top_model_p_distinct` `K=1..3` (`19/19` on 19 slates is far too small to distinguish `97%` from `99%` true hit rate).
- **Unknown:** Real-ask Kalshi EV of NBA, NFL, and NHL favored-team positive alt-spread cushions (0 graded legs in `forward_tracker/log.jsonl`).

---

## 2. Out-of-Sample Leg Performance (`forward_tracker`, Dec 3–22, 2026)

Source: `research/forward_tracker/log.jsonl` (last pre-tip snapshot per unique leg; 3 corrupt lines skipped) joined to `results.jsonl`. Exact Kalshi taker fee `ceil_to_centicent(P + 0.07*P*(1-P)) - P`.

### 2.1 Overall & By Sport

| Segment | n | Games | Dates | Hit % | Mean Ask | Hit − Ask | Post-Fee ROI | Game 95% CI | Date 95% CI | Brier (Ask / Model / Cal) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| **Overall** | 28,117 | 910 | 19 | 83.47% | 84.36% | −0.89 pp | **−2.03%** | [−2.79%, −1.33%] | [−2.66%, −1.39%] | 0.1267 / 0.1321 / 0.1312 |
| **NBA** | 11,639 | 89 | 15 | 82.59% | 83.40% | −0.81 pp | **−2.04%** | [−2.93%, −1.20%] | [−3.36%, −0.93%] | 0.1366 / 0.1375 / 0.1358 |
| **NCAAB** | 14,342 | 722 | 19 | 84.34% | 85.33% | −0.99 pp | **−2.04%** | [−3.22%, −0.84%] | [−3.00%, −1.16%] | 0.1170 / 0.1268 / 0.1267 |
| **NHL** | 2,136 | 99 | 14 | 82.40% | 83.08% | −0.68 pp | **−1.92%** | [−4.83%, +0.69%] | [−3.76%, −0.08%] | 0.1387 / 0.1377 / 0.1369 |

### 2.2 By Ask Price Band

| Ask Band | n | Hit % | Mean Ask | Hit − Ask | Post-Fee ROI | Date 95% CI |
|---|---:|---:|---:|---:|---:|---|
| `<0.70` | 2,627 | 59.99% | 60.55% | −0.56 pp | −3.52% | [−7.30%, +0.27%] |
| `0.70–0.80` | 5,770 | 74.87% | 74.73% | +0.14 pp | −1.55% | [−3.15%, −0.03%] |
| `0.80–0.85` | 3,698 | 81.39% | 82.11% | −0.71 pp | −2.10% | [−3.75%, −0.41%] |
| `0.85–0.90` | 4,857 | 86.29% | 87.09% | −0.80 pp | −1.81% | [−2.78%, −0.87%] |
| `0.90–0.95` | 5,852 | 91.16% | 92.04% | −0.87 pp | −1.50% | [−2.13%, −0.85%] |
| `0.95+` | 5,313 | **94.80%** | **97.21%** | **−2.40 pp** | **−2.66%** | **[−4.04%, −1.69%]** |

### 2.3 By Sport × Market × Side

| Sport × Market × Side | n | Games | Hit % | Mean Ask | Hit − Ask | Post-Fee ROI | Game 95% CI | Brier (Model / Cal / Ask) |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `nba|player_threes|yes` | 948 | 89 | 81.65% | 80.97% | +0.67 pp | −0.45% | [−3.28%, +2.39%] | 0.1458 / 0.1438 / 0.1443 |
| `nba|player_assists|yes` | 776 | 89 | 84.02% | 83.69% | +0.33 pp | −0.67% | [−3.70%, +2.09%] | 0.1332 / 0.1302 / 0.1312 |
| `ncaab|total|no` | 3,222 | 704 | 87.34% | 87.60% | −0.26 pp | −1.11% | [−3.65%, +1.30%] | 0.1099 / 0.1098 / 0.1065 |
| `nba|player_rebounds|no` | 1,951 | 88 | 83.34% | 83.55% | −0.21 pp | −1.32% | [−3.62%, +0.90%] | 0.1305 / 0.1321 / 0.1335 |
| `ncaab|spread|yes` | 1,190 | 388 | 81.51% | 81.89% | −0.38 pp | −1.47% | [−5.46%, +2.39%] | 0.1430 / 0.1414 / 0.1201 |
| `nhl|player_points|no` | 2,082 | 99 | 82.66% | 83.15% | −0.49 pp | −1.68% | [−4.67%, +1.14%] | 0.1366 / 0.1351 / 0.1357 |
| `ncaab|moneyline|yes` | 424 | 423 | 79.72% | 80.37% | −0.65 pp | −1.96% | [−6.14%, +2.22%] | 0.1533 / 0.1515 / 0.1345 |
| `nba|player_rebounds|yes` | 1,343 | 89 | 82.50% | 83.32% | −0.82 pp | −2.08% | [−4.45%, +0.22%] | 0.1404 / 0.1372 / 0.1377 |
| `ncaab|spread|no` | 5,282 | 702 | 86.14% | 87.50% | −1.36 pp | −2.28% | [−3.99%, −0.64%] | 0.1139 / 0.1136 / 0.1025 |
| `nba|player_threes|no` | 2,104 | 88 | 83.36% | 84.56% | −1.20 pp | −2.41% | [−4.38%, −0.34%] | 0.1311 / 0.1299 / 0.1304 |
| `nba|player_points|yes` | 1,050 | 89 | 79.81% | 80.74% | −0.93 pp | −2.43% | [−5.20%, +0.26%] | 0.1616 / 0.1542 / 0.1544 |
| `ncaab|total|yes` | 4,224 | 714 | 81.06% | 82.34% | −1.28 pp | −2.63% | [−5.54%, +0.17%] | 0.1487 / 0.1493 / 0.1404 |
| `nba|player_assists|no` | 1,479 | 89 | 83.50% | 84.96% | −1.46 pp | −2.67% | [−5.02%, −0.31%] | 0.1286 / 0.1280 / 0.1291 |
| `nba|player_points|no` | 1,988 | 88 | 81.79% | 83.36% | −1.57 pp | −2.94% | [−5.04%, −0.87%] | 0.1409 / 0.1391 / 0.1399 |
| `nhl|player_points|yes` | 54 | 35 | 72.22% | 80.41% | −8.19 pp | −11.33% | [−25.89%, +5.14%] | 0.1799 / 0.2055 / 0.2547 |

### 2.4 Top Single-Leg Sub-Segments (`sport × market × side × ask_band`, `n >= 30`)

Only **two** cells out of all `n >= 30` slices had a positive bootstrap CI lower bound—and one of them is degenerate due to 0 misses:
1. `nhl|player_points|no|0.80-0.85` (`n=356`, 97 games): hit **87.64%** vs ask **82.21%** (`+5.43 pp`), post-fee ROI **+5.29%** (game CI `[+0.29%, +9.98%]`, date CI `[+0.76%, +9.40%]`). *Caveat: unadjusted for multiple testing across ~80 slices.*
2. `ncaab|moneyline|yes|0.95+` (`n=110`, 110 games): hit **100.00%** (110/110) vs ask **97.88%** (`+2.12 pp`), post-fee ROI **+2.01%**. *Caveat: 0 misses makes the bootstrap CI degenerate; exact Wilson 95% CI is `[96.63%, 100.00%]`, which includes break-even `98.03%` (ask + fee).*

---

## 3. Favored-Team Positive Alt-Spread Cushions

### 3.1 Real Kalshi Asks (`forward_tracker/log.jsonl`)
- **NBA, NFL, NHL spread legs in `forward_tracker/log.jsonl`:** **0** (not logged by forward tracker; `real_kalshi_combos.jsonl` contains only ungraded/combo-embedded legs: 80 NBA spread NO, 57 NHL spread NO, 13 NFL spread NO).
- **NCAAB spread NO (`n = 5,282` total; `2,971` matched to ML favorite/underdog via `game_id`):**
  - **Favored-team positive alt-spread cushions (NO on underdog winning by > T.5 = favorite +T.5):** `n = 1,179` legs across `336` games, `18` dates:
    - Hit rate **87.87%** (Wilson CI `[85.88%, 89.61%]`) vs Mean Ask **90.30%** (`hit - ask = -2.43 pp`) vs Mean Model `p` **92.39%** (`-4.52 pp` overconfidence!).
    - Post-fee ROI **−3.28%** (game CI `[−6.70%, −0.25%]`, date CI `[−6.89%, +0.17%]`).
  - **Underdog positive alt-spread cushions (NO on favorite winning by > T.5 = underdog +T.5):** `n = 1,792` legs across `412` games, `18` dates:
    - Hit rate **86.27%** vs Mean Ask **87.68%** (`−1.41 pp`), post-fee ROI **−2.32%** (date CI `[−3.89%, −0.81%]`).

### 3.2 Multi-Season Historical Closing-Spread Cushion Hit Rates (Read-Only `game_lines.db` + `nba_espn_2023_2026.csv`)

Without Kalshi asks, these give the **empirical hit rate ceiling** and **maximum break-even Kalshi ask** (after exact Kalshi taker fee) for favored-team positive cushions:

| Sport & Dataset | Games | Cushion | All Favorites Hit % [95% Wilson CI] | Max BE Ask | Strong Favs (`>=5.5`, NHL `>=1.5`) Hit % | Strong Fav Max BE Ask |
|---|---:|---|---:|---:|---:|---:|
| **NHL** (`2026-10-21..12-22`) | 426 | +1.5 | 79.34% [75.24%, 82.92%] | 0.78 | 79.90% (n=403) | 0.78 |
| **NHL** (`2026-10-21..12-22`) | 426 | +2.5 | 86.39% [82.80%, 89.32%] | 0.85 | 86.85% (n=403) | 0.85 |
| **NHL** (`2026-10-21..12-22`) | 426 | +3.5 | 94.84% [92.31%, 96.56%] | 0.94 | 95.28% (n=403) | 0.94 |
| **NBA** (`2023–2026` multi-season) | 3,691 | +1.5 | 70.96% [69.47%, 72.40%] | 0.69 | 79.34% (n=2,169) | 0.78 |
| **NBA** (`2023–2026` multi-season) | 3,691 | +5.5 | 79.63% [78.30%, 80.89%] | 0.78 | 87.09% (n=2,169) | 0.86 |
| **NBA** (`2023–2026` multi-season) | 3,691 | +10.5 | 88.49% [87.41%, 89.48%] | 0.87 | 93.08% (n=2,169) | 0.92 |
| **NFL** (`1999–2026`) | 7,465 | +1.5 | 68.52% [67.46%, 69.56%] | 0.66 | 77.98% (n=3,260) | 0.76 |
| **NFL** (`1999–2026`) | 7,465 | +6.5 | 82.53% [81.65%, 83.38%] | 0.81 | 88.99% (n=3,260) | 0.88 |
| **NFL** (`1999–2026`) | 7,465 | +10.5 | 89.69% [88.98%, 90.35%] | 0.88 | 93.65% (n=3,260) | 0.93 |
| **CBB** (`2026-11-29..12-22`) | 930 | +1.5 | 77.63% [74.85%, 80.20%] | 0.76 | 89.02% (n=601) | 0.88 |
| **CBB** (`2026-11-29..12-22`) | 930 | +5.5 | 85.48% [83.07%, 87.60%] | 0.84 | 92.51% (n=601) | 0.91 |
| **CBB** (`2026-11-29..12-22`) | 930 | +10.5 | 93.33% [91.55%, 94.77%] | 0.92 | 96.84% (n=601) | 0.96 |

*Takeaway:* Even strong favorites (`>=5.5`) getting `+10.5` lose **6.35%–6.92%** of the time in NFL/NBA (and NHL favorites `+1.5` lose **20.1%** of the time). They are not "99% locks," and on Kalshi NCAAB where real asks exist, they lose **−3.28% ROI**.

---

## 4. Actual Placed & Settled Kalshi Tickets (`data/real_kalshi_combos.jsonl`)

Deduplicated by unique ticket/ticker (excluding `paper=True` and leg-grade duplicate rows; crediting 3 pre-settlement cashouts with their recorded `realized_pnl_on_close_row`):

- **Total unique settled tickets:** **476** | **Wins:** **11 (2.31%, Wilson CI `[1.30%, 4.09%]`)** | **Staked:** **$1,148.73** | **Realized Revenue:** **$127.88** | **Net P&L:** **−$1,020.85** | **ROI:** **−88.87%** (date-clustered 95% CI `[−98.59%, −71.70%]`).
- **Empirical RFQ fill/posted multiplier retention:**
  - `real_kalshi_combos.jsonl` (`n = 255`): mean **0.6014**, median **0.5843** (K=6–10: `0.903`, K=11–16: `0.720`, K=17–25: `0.584`, K=26+: `0.517`).
  - `slq012_fill_level.csv` (`n = 196`): mean **0.6164**, median **0.5949**.

| Leg Count Bucket | Tickets | Wins | Hit % | Staked | Revenue | Net P&L | ROI | Median Mult |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `1` | 6 | 1 | 16.67% | $1.17 | $1.00 | −$0.17 | −14.8% | 4.87x |
| `2–3` | 6 | 1 | 16.67% | $8.31 | $2.14 | −$6.17 | −74.3% | 28.37x |
| `4–5` | 7 | 1 | 14.29% | $32.37 | $30.74 | −$1.63 | −5.0% | 164.01x |
| `6–10` | 34 | 2 | 5.88% | $133.94 | $8.55 | −$125.39 | −93.6% | 71.95x |
| `11–16` | 96 | 0 | 0.00% | $319.68 | $0.00 | −$319.68 | −100.0% | 262.06x |
| `17–25` | 94 | 4 | 4.25% | $217.86 | $29.29 | −$188.58 | −86.6% | 118.38x |
| `26+` | 233 | 2 | 0.86% | $435.39 | $56.16 | −$379.23 | −87.1% | 311.59x |

| Multiplier Bucket | Tickets | Wins | Hit % | Staked | Revenue | Net P&L | ROI |
|---|---:|---:|---:|---:|---:|---:|---:|
| `1.00–1.50x` | 3 | 0 | 0.00% | $3.08 | $0.00 | −$3.08 | −100.0% |
| `1.50–2.00x` | 4 | 2 | 50.00% | $4.81 | $4.03 | −$0.78 | −16.1% |
| `2.00–3.00x` | 4 | 1 | 25.00% | $7.04 | $6.66 | −$0.38 | −5.4% |
| `3.00–5.00x` | 16 | 5 | 31.25% | $26.49 | $48.87 | +$22.38 | +84.5% |
| `5.00–10.00x` | 14 | 0 | 0.00% | $31.90 | $0.00 | −$31.90 | −100.0% |
| `10.00–50.00x` | 67 | 3 | 4.48% | $169.68 | $68.32 | −$101.36 | −59.7% |
| `50.00x+` | 364 | 0 | 0.00% | $905.72 | $0.00 | −$905.72 | −100.0% |

---

## 5. Empirical Same-Slate $1 Daily Rollover Curves (Dec 3–22, 2026; 19 Slates)

Built strictly from real pre-tip Kalshi asks in `forward_tracker/log.jsonl` + `results.jsonl`, explicitly preserving same-slate correlation.
- **Seq Mult** = frictionless sequential single-leg rollover `prod(1 / (ask + fee_exact))`.
- **RFQ Mult** = `Seq Mult * rfq_haircut` (`1.000` for `K=1`, `0.881` for `K=2..3`, `0.850` for `K=4..5`, `0.820` for `K=6..10`, `0.700` for `K=11..16`, `0.608` for `K>16`).

### 5.1 By Leg Count `K` — Highest-Ask Chalk, Distinct Games (`top_ask_distinct_games`)

| K | Slates | Wins | Emp Hit % | Naive `prod(model_p)` | Naive `prod(ask)` | Seq Mult | BE Hit % | Seq 1d ROI [Date 95% CI] | RFQ Mult | RFQ 1d ROI | 7d / 14d / 30d Surv | P($1→$2 / $10) | Kelly `f*` |
|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---|---:|
| **1** | 19 | 18 | 94.7% | 97.3% | 99.0% | 1.009x | 99.1% | −4.4% [−15.0%, +0.9%] | 1.009x | −4.4% | 68.5% / 46.9% / 19.8% | 1.7% / 0.0% | 0 |
| **2** | 19 | 18 | 94.7% | 94.7% | 97.9% | 1.020x | 98.0% | −3.3% [−14.2%, +2.4%] | 0.899x | −14.8% | 68.5% / 46.9% / 19.8% | 15.1% / 0.2% | 0 |
| **3** | 19 | 16 | 84.2% | 90.8% | 96.6% | 1.033x | 96.8% | −12.9% [−29.6%, +3.3%] | 0.910x | −23.3% | 30.0% / 9.0% / 0.6% | 2.3% / 0.0% | 0 |
| **4** | 19 | 15 | 78.9% | 87.0% | 95.2% | 1.048x | 95.4% | −17.1% [−38.9%, +0.3%] | 0.891x | −29.5% | 19.1% / 3.7% / 0.1% | 2.9% / 0.0% | 0 |
| **5** | 19 | 15 | 78.9% | 83.5% | 92.9% | 1.087x | 92.0% | −13.4% [−33.8%, +7.0%] | 0.924x | −26.4% | 19.1% / 3.7% / 0.1% | 11.9% / 0.1% | 0 |
| **6** | 18 | 14 | 77.8% | 81.2% | 94.1% | 1.058x | 94.5% | −17.7% [−41.2%, −0.1%] | 0.867x | −32.5% | 17.2% / 3.0% / 0.1% | 3.8% / 0.0% | 0 |
| **8** | 18 | 14 | 77.8% | 76.6% | 92.2% | 1.079x | 92.7% | −16.2% [−40.1%, +1.8%] | 0.885x | −31.3% | 17.2% / 3.0% / 0.1% | 8.1% / 0.0% | 0 |
| **10** | 18 | 12 | 66.7% | 68.0% | 90.2% | 1.100x | 90.9% | −26.8% [−51.2%, −2.4%] | 0.902x | −40.0% | 5.9% / 0.3% / 0.0% | 3.9% / 0.0% | 0 |
| **12** | 18 | 12 | 66.7% | 62.3% | 88.2% | 1.123x | 89.0% | −25.4% [−50.3%, −0.6%] | 0.786x | −47.8% | 5.9% / 0.3% / 0.0% | 8.8% / 0.0% | 0 |
| **16** | 17 | 12 | 70.6% | 54.5% | 84.1% | 1.175x | 85.1% | −18.0% [−45.4%, +2.6%] | 0.823x | −42.6% | 8.7% / 0.8% / 0.0% | 17.5% / 0.5% | 0 |

*(Allowing same-game legs in `top_ask_any_game` is strictly worse at `K=4..8`: e.g., `K=4` drops from `78.9%` to `73.7%`, `seqROI = -22.5%`.)*

### 5.2 By Target Multiplier Bucket (Chalk `ask >= 0.90`, Distinct Games)

| Target Mult Bucket | Slates | Wins | Avg K | Emp Hit % | Naive `prod(ask)` | Seq Mult | BE Hit % | Seq 1d ROI [Date 95% CI] | RFQ Mult | RFQ 1d ROI | 7d Surv | P($1→$2 / $10) | Kelly `f*` |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|
| `1.05–1.20x` | 19 | 15 | 5.84 | 78.9% | 93.8% | 1.061x | 94.2% | −16.2% [−38.4%, +0.5%] | 0.870x | −31.3% | 19.1% | 5.9% / 0.0% | 0 |
| `1.20–1.50x` | 18 | 11 | 18.22 | 61.1% | 81.5% | 1.210x | 82.7% | −26.0% [−53.0%, +0.9%] | 0.736x | −55.0% | 3.2% | 13.9% / 0.2% | 0 |
| `1.50–2.00x` | 16 | 7 | 35.19 | 43.8% | 63.7% | 1.522x | 65.7% | −33.5% [−71.4%, +4.5%] | 0.925x | −59.5% | 0.3% | 19.1% / 0.7% | 0 |
| `2.00–3.00x` | 10 | 1 | 55.10 | 10.0% | 46.2% | 2.051x | 48.8% | −79.8% [−100.0%, −39.5%] | 1.247x | −87.7% | 0.0% | 10.0% / 0.0% | 0 |
| `3.00–5.00x` | 3 | 0 | 85.00 | 0.0% | 30.1% | 3.052x | 32.8% | −100.0% | 1.856x | −100.0% | 0.0% | 0.0% / 0.0% | 0 |
| `5.00x+` | 2 | 0 | 113.00 | 0.0% | 17.3% | 5.104x | 19.6% | −100.0% | 3.103x | −100.0% | 0.0% | 0.0% / 0.0% | 0 |

### 5.3 Alternative Selection Rules & All-In vs Kelly Growth Comparison
- **`top_cal_p_distinct`:** Negative single-day ROI across every `K=1..16` (`-2.3%` at `K=2` to `-27.7%` at `K=10`; Kelly `f* = 0`).
- **`top_model_p_distinct`:** `19/19` at `K=1..3` (`+1.7%`, `+3.3%`, `+5.6%` seq ROI; **degenerate 0-miss CI**, Wilson hit CI `[83.2%, 100.0%]` includes break-even; RFQ ROI still **−9.0% / −6.9%** at `K=2..3`). Drops to **−2.5% to −8.5%** at `K=6..12`.
- **`top_cal_ev_distinct` (target `1.20–1.50x`, avg `K=1.16`):** `16/19` (`84.2%`, seq mult `1.342x`, seq ROI `+12.7%`, date CI `[−9.7%, +33.2%]`—not statistically significant; 7d survival only `30.0%`, `P($1→$10) = 25.3%`).
- **All-in vs Partial-Bankroll / Kelly:** Whenever `E[R] <= 0` (which holds for every verified chalk/combo rule above), **optimal Kelly fraction `f* = 0`** (do not bet). Even if a single-leg segment achieved a genuine `+2%` edge at `1.02x`–`1.30x`, optimal compounding is **fractional Kelly on single-leg CLOB orders**, never an all-in rollover (`E[log(1+R)] = -inf`) and never an RFQ combo (which forfeits `12%–40%` of multiplier on entry).
