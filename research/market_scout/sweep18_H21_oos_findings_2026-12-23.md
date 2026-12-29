# Sweep 18 — H21 Out-of-Sample Scoring: Kalshi NCAAB Alt Spreads & Totals vs Devigged DraftKings Close (Dec 9–22, 2026 PT)

- **Scored:** Wednesday, Dec 23, 2026 ~04:00 AM PT (due on or after Dec 23, 2026 PT per `prereg_2026-12-09_sweep18_H21_ncaab_book_gap.md`).
- **Script:** `research/market_scout/sweep18_H21_oos_score.py`
- **Output JSON:** `research/market_scout/sweep18_H21_results_2026-12-09_2026-12-22.json`
- **Inputs (read-only):** `research/forward_tracker/log.jsonl`, `research/forward_tracker/results.jsonl`, `research/market_scout/sweep17_settlements.jsonl`, `data/cbb/games.parquet`, `data/cbb/closing_all_books.parquet` (DraftKings), public Kalshi `GET /trade-api/v2/markets`. Paper only; no orders.

## Setup & Sample
- Historical alt-conversion sigmas (2025–26 seasons, DK close vs finals, n = 4,770 games, zero Kalshi data): `σ_total = 16.811`, `σ_margin = 11.161`.
- **9,380** unique pre-tip Kalshi NCAAB spread/total legs across **12 active slates** (Dec 9–22, 2026 PT); **8,923 scored** across **448 games** (0 API errors, 0 unsettled).
- Dropped: 16 unmapped events, 39 events with no DK line (402 legs total without a mapped game/DK line), 55 unparseable legs.
- Pooled OOS (n = 8,923, 448 games): hit **84.32%** vs mean ask **85.25¢** vs mean `p_book` **83.94¢**, net ROI after taker fee **−1.97%** (95% game-clustered CI **[−3.47%, −0.44%]**; Half A Dec 9–15: −1.64% on 192 games; Half B Dec 16–22: −2.22% on 256 games).

## Preregistered Results (net ROI at pick ask after `ceil(0.07*p*(1-p))` taker fee; 95% game-clustered bootstrap CIs, 2,000 reps, seed 20261209)

| Bucket (`gap = p_book - ask - fee(ask)`) | n | Games | Hit % | Mean ask | Mean `p_book` | Net ROI | 95% CI | Half A (Dec 9–15) | Half B (Dec 16–22) |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| **H21a: `gap >= +0.03`** (Kalshi ≥ 3¢ cheap) | 105 | 57 | 73.33% | 78.88¢ | 84.27¢ | **−8.28%** | [−22.79%, +4.26%] | −15.70% | −3.42% |
| Middle: `-0.03 < gap < +0.03` | 6,137 | 448 | 87.34% | 87.26¢ | 86.88¢ | **−0.67%** | [−2.09%, +0.82%] | −0.96% | −0.45% |
| **Descriptive: `gap <= -0.03`** (Kalshi ≥ 3¢ rich) | 2,681 | 433 | 77.84% | 80.90¢ | 77.19¢ | **−4.91%** | **[−8.38%, −1.71%]** | **−2.69%** | **−6.81%** |
| Complement: `gap > -0.03` | 6,242 | 448 | 87.10% | 87.12¢ | 86.83¢ | **−0.79%** | [−2.23%, +0.78%] | −1.17% | −0.50% |
| **Pooled** | 8,923 | 448 | 84.32% | 85.25¢ | 83.94¢ | **−1.97%** | [−3.47%, −0.44%] | −1.64% | −2.22% |

### 1. Primary H21a (`gap >= +0.03`): **FAILS OOS (DEAD)**
- In-sample (Dec 3–8): +8.8% [−13.8%, +24.1%] (n = 36, 19 games).
- OOS (Dec 9–22): **−8.28%** [−22.79%, +4.26%] (n = 105, 57 games; negative in both halves: −15.70% / −3.42%).
- **Confidence: medium** that buying Kalshi NCAAB spread/total legs merely because `p_book - ask - fee >= +0.03` has **no positive edge**.

### 2. H21b (`Brier(p_book) - Brier(ask)`): **CONFIRMED NULL OOS**
- `Brier(p_book) = 0.11606`, `Brier(ask) = 0.11667`, diff = **−0.00061**, 95% CI **[−0.0014, +0.0002]** (in-sample was −0.00005 [−0.0008, +0.0007]).
- **Confidence: high** (448 OOS games + 231+ IS games): devigged DK closing lines with normal alt conversion do not beat Kalshi pre-tip asks on Brier score overall.

### 3. H21c (`ask - p_book` by market × side × ask bucket): **STRONGLY REPLICATED OOS**
| Market × Side | 50–75¢ | 75–90¢ | 90–95¢ | 95–99.5¢ |
|---|---:|---:|---:|---:|
| `spread | yes` | +0.59¢ (n=172) | −0.14¢ (n=177) | −0.37¢ (n=96) | −0.02¢ (n=209) |
| `spread | no` | +0.65¢ (n=499) | +0.19¢ (n=827) | +0.22¢ (n=525) | +0.61¢ (n=1,597) |
| `total | yes` | **+1.51¢** (n=722) | **+2.39¢** (n=957) | **+2.73¢** (n=635) | **+2.56¢** (n=382) |
| `total | no` | **+2.07¢** (n=133) | **+2.02¢** (n=800) | **+1.90¢** (n=659) | **+2.13¢** (n=343) |

- Spreads sit within **−0.4¢ to +0.7¢** of the devigged DK book.
- **Totals sit +1.5¢ to +2.7¢ ABOVE the book on BOTH sides across every bucket.** Crucially, in the 95–99.5¢ tail, realized hit rates track `p_book`, not the Kalshi ask:
  - `total | yes | 95–99.5¢`: ask 96.69¢ vs `p_book` 94.13% vs realized hit **94.50%** (ROI **−2.49%**, n = 382).
  - `total | no  | 95–99.5¢`: ask 97.10¢ vs `p_book` 94.96% vs realized hit **93.59%** (ROI **−3.81%**, n = 343).
  - This confirms a **real structural Kalshi overround on alt totals**, not merely normal-σ modeling error.

### 4. Descriptive Rich-Leg Filter (`gap <= -0.03`): **STRONGLY REPLICATED OOS (HIGH CONFIDENCE)**
- In-sample (Dec 3–8): −3.9% [−7.4%, −0.5%] (n = 1,489, 231 games; halves −2.0% / −6.9%).
- OOS (Dec 9–22): **−4.91%** **[−8.38%, −1.71%]** (n = 2,681, 433 games; halves **−2.69%** / **−6.81%**).
- Negative in **all four** market × side subgroups: `spread|yes` −14.68% (n=119), `spread|no` −5.49% (n=419), `total|yes` −4.29% (n=1,468), `total|no` −4.59% (n=675).
- Dropping `gap <= -0.03` legs leaves `gap > -0.03` (n = 6,242, 448 games) at **−0.79%** [−2.23%, +0.78%] (roughly just the taker fee), saving **~4.1 pp/leg** vs rich legs (and ~1.2 pp/leg vs pooled).
- **Confidence: high** (CI excludes 0, 433 games OOS, both date halves negative, replicates IS).

## Blunt Verdict & Handoffs
1. **No betting edge** from Kalshi-vs-DK gaps on NCAAB alt spreads/totals (H21a dead at −8.28% OOS).
2. **Actionable filter (high confidence) for Bet Placer & Strategy Lab:** Reject any NCAAB spread or total leg where Kalshi `ask + fee(ask)` is **≥ 3¢ above** the devigged sportsbook probability (`p_book - ask - fee(ask) <= -0.03`). In particular, high-priced Kalshi alt totals (90–99.5¢, both overs and unders) carry a structural ~2–2.7¢ overround and realize −1.5% to −3.8% net ROI. Caveat: OOS used DK closing line at tip; live filtering must use contemporaneous DK/consensus lines.
3. **For Model Researcher:** `p_book` from DK close + normal alt conversion matches realized hit rates in the 90–99.5¢ totals tail far better than Kalshi asks do (mean `p_book` 83.94% vs hit 84.32% pooled).
