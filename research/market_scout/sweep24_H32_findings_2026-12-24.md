# Sweep 24 / H32 Findings: NBA & NHL Kalshi Game-Line FLB, Devigged Book Gaps & Spread-Width Tax

- **Date:** Thursday, Dec 24, 2026 ~8:05 PM PT (America/Los_Angeles)
- **Preregistration:** `research/market_scout/prereg_2026-12-24_H32_nba_nhl_gameline_flb_and_book_gap.md` (commit `a86747c10`, frozen **before** querying any outcomes)
- **Script / Output:** `research/market_scout/sweep24_H32_score.py`, `research/market_scout/sweep24_H32_results_2026-12-24.json` (strictly read-only `data/master.db`, `mode=ro&immutable=1`)
- **Sample:** **51,812** graded pre-tip Kalshi game-line sides (`ML`, `SPREAD`, `TOTAL`) across **718** completed games (**367 NBA** Oct 20–Dec 24 + **351 NHL** Oct 20–Dec 19; **0** pushes/ties excluded). All ROIs are **net after exact Kalshi centicent taker fees** with game-clustered bootstrap 95% CIs (`B = 2,000`, seed `20261224`).

---

## Executive Verdict
- **H32a (NBA & NHL Game-Line FLB): NO ACTIONABLE TAKER EDGE — 0 / 36 `(sport × market × bucket)` cells pass gate (HIGH confidence).**
  - Every pooled bucket in both NBA (`-3.95% [-4.11%, -3.82%]`, `n = 42,746`) and NHL (`-4.75% [-5.25%, -4.29%]`, `n = 9,066`) has negative net taker ROI.
  - **NHL exhibits strong structural FLB (HIGH confidence):** `ROI(F2 ∪ F3) - ROI(L1 ∪ L2) = +12.79 pp [+4.52, +21.51]` (Oct–Nov `+11.75 pp [+2.10, +20.58]`, Dec `+15.35 pp [-1.26, +31.33]`). NHL deep longshots (`L1 [0.02, 0.20)`, `n = 1,993`) lose **`-24.07% [-35.78%, -11.83%]`** (Dec: `-26.30%`), yet even NHL's best favorite bucket (`F2 [0.80, 0.90)`, `n = 1,267`, `+0.89 pp` gross) is flat after taker fees at **`-0.04% [-2.38%, +2.18%]`**.
  - **NBA shows NO significant FLB (`+4.18 pp [-3.09, +11.73]`)** because NBA alt-line heavy favorites (`F2` and `F3`) actually hit **`-1.87 pp` to `-2.04 pp` BELOW their executable ask** (`F2` net ROI `-3.23% [-5.07%, -1.37%]`, `F3` `-2.63% [-4.05%, -1.27%]`, consistent across Oct–Nov and Dec).
- **H32b (Kalshi vs Devigged DraftKings & LowVig.ag Exact-Line Gaps): DEAD / NO TAKER EDGE (HIGH confidence on scarcity; LOW on rare `>=+1pp` tail).**
  - Across **4,022** exact-line matches with DraftKings (`701` games), **97.34%** (`3,915 / 4,022`) have `gap_net < 0` (Kalshi ask + fee > devigged DK fair).
  - Only **29 / 4,022 (0.72%, 25 games)** clear `gap_net >= +0.01`, and their realized net ROI is **`-17.89% [-56.55%, +22.19%]`** (NBA `n = 27`, `-21.66% [-62.91%, +18.56%]`; NHL `n = 2`).
  - Against sharp **`LowVig.ag`** (Oct–Nov NBA, `n = 218`, `64` games), **95.87%** (`209 / 218`) have `gap_net < 0` and only `2 / 218` clear `+0.01`.
- **H32c (Quoted Spread-Width Tax): CONFIRMED — wide-spread game lines are a severe trap (HIGH confidence on Full sample).**
  - **NBA:** `tight (<= 2c)` `-3.64% [-3.71%, -3.57%]` (`n = 35,183`) vs `wide (> 5c)` **`-20.28% [-34.33%, -8.77%]`** (`n = 175`, `40g`); diff **`+16.65 pp [+4.71, +31.72]`** (Oct–Nov `+15.70 pp`, Dec `+16.92 pp`).
  - **NHL:** `tight (<= 2c)` `-3.56% [-3.67%, -3.43%]` (`n = 8,353`) vs `medium (2–5c]` `-12.45% [-17.81%, -8.25%]` (`n = 471`) vs `wide (> 5c)` **`-43.11% [-50.47%, -37.59%]`** (`n = 242`, `115g`); diff **`+39.54 pp [+33.92, +46.83]`** (driven by Oct–Nov `n = 227`, `+41.72 pp`; Dec had only `n = 15` wide NHL quotes as Kalshi tightened NHL books).

---

## 1. H32a — Fee-Adjusted FLB by Sport & Price Bucket (Full vs Dec OOS)

### NBA (`n = 42,746`, 367 games; FLB diff `F2∪F3 − L1∪L2 = +4.18 pp [-3.09, +11.73]`)
| Bucket | n (games) | Hit % | Mean Ask % | Gap (pp) | Net ROI (centicent) | 95% Cluster CI | Dec OOS Net ROI |
|---|---:|---:|---:|---:|---:|---|---:|
| ALL | 42,746 (367) | 48.31% | 49.18% | -0.87 | -3.95% | [-4.11%, -3.82%] | -4.14% |
| L1 [0.02, 0.20) | 10,264 (354) | 10.18% | 10.29% | -0.11 | -6.85% | [-17.26%, +4.92%] | -8.20% |
| L2 [0.20, 0.40) | 7,706 (360) | 28.81% | 29.59% | -0.78 | -7.17% | [-12.55%, -2.46%] | -2.60% |
| M  [0.40, 0.60) | 7,260 (357) | 48.43% | 49.13% | -0.70 | -4.77% | [-5.44%, -4.10%] | -5.35% |
| F1 [0.60, 0.80) | 7,705 (358) | 68.48% | 69.21% | -0.73 | -3.12% | [-5.22%, -0.96%] | -4.97% |
| F2 [0.80, 0.90) | 4,420 (356) | 82.96% | 84.83% | -1.87 | -3.23% | [-5.07%, -1.37%] | -4.41% |
| F3 [0.90, 0.98] | 5,391 (352) | 91.36% | 93.39% | -2.04 | -2.63% | [-4.05%, -1.27%] | -2.04% |

### NHL (`n = 9,066`, 351 games; FLB diff `F2∪F3 − L1∪L2 = +12.79 pp [+4.52, +21.51]`)
| Bucket | n (games) | Hit % | Mean Ask % | Gap (pp) | Net ROI (centicent) | 95% Cluster CI | Dec OOS Net ROI |
|---|---:|---:|---:|---:|---:|---|---:|
| ALL | 9,066 (351) | 46.77% | 47.92% | -1.15 | -4.75% | [-5.25%, -4.29%] | -3.86% |
| L1 [0.02, 0.20) | 1,993 (349) | 8.88% | 11.02% | -2.14 | -24.07% | [-35.78%, -11.83%] | -26.30% |
| L2 [0.20, 0.40) | 1,840 (351) | 26.25% | 27.40% | -1.15 | -8.79% | [-15.42%, -2.36%] | -9.70% |
| M  [0.40, 0.60) | 1,784 (351) | 47.81% | 49.65% | -1.84 | -6.95% | [-8.57%, -5.35%] | -6.72% |
| F1 [0.60, 0.80) | 1,634 (351) | 70.38% | 71.07% | -0.69 | -2.90% | [-5.44%, -0.35%] | -0.35% |
| F2 [0.80, 0.90) | 1,267 (350) | 85.08% | 84.19% | +0.89 | -0.04% | [-2.38%, +2.18%] | +1.35% |
| F3 [0.90, 0.98] | 548 (350) | 91.06% | 92.40% | -1.34 | -1.98% | [-4.61%, +0.49%] | -1.28% |

### By Market (Full vs Oct–Nov vs Dec, plus 1-contract cent-rounded fee sensitivity)
| Sport & Market | n (games) | Full Net ROI (centicent) | 95% CI | Full Net ROI (1c fee) | Oct–Nov ROI | Dec ROI |
|---|---:|---:|---|---:|---:|---:|
| NBA ML | 734 (367) | -3.83% | [-3.90%, -3.76%] | -4.62% | -3.77% | -3.98% |
| NBA SPREAD | 21,678 (352) | -3.90% | [-4.11%, -3.69%] | -4.81% | -3.86% | -4.01% |
| NBA TOTAL | 20,334 (352) | -4.01% | [-4.14%, -3.90%] | -4.84% | -3.91% | -4.28% |
| NHL ML | 702 (351) | -4.15% | [-4.21%, -4.09%] | -4.77% | -4.10% | -4.27% |
| NHL SPREAD | 2,808 (351) | -3.63% | [-3.79%, -3.50%] | -4.55% | -3.65% | -3.58% |
| NHL TOTAL | 5,556 (351) | -5.45% | [-6.21%, -4.69%] | -6.40% | -6.06% | -3.95% |

- **Main vs Alt lines (`SPREAD + TOTAL`):** NBA main `-4.52% [-4.56%, -4.48%]` (`n = 1,074`) vs alt `-3.89% [-3.99%, -3.78%]` (`n = 40,823`); NHL main `-4.37% [-4.54%, -4.25%]` (`n = 1,404`) vs alt `-4.89% [-5.58%, -4.30%]` (`n = 6,960`). All `F2`/`F3` and `L1` sides live on the alt ladders.
- **0 / 36 `(sport × market × bucket)` cells** passed the pre-committed positive-edge gate (`n >= 100`, `games >= 30`, `CI_lo > 0%`).

---

## 2. H32b — Kalshi vs Devigged DraftKings & LowVig.ag Exact-Line Gaps
| Benchmark & `gap_net` Bucket | n (games) | Hit % | Mean Ask % | Net ROI | 95% Cluster CI | Dec n / ROI |
|---|---:|---:|---:|---:|---|---|
| **DraftKings ALL (NBA+NHL)** | 4,022 (701) | 50.00% | 50.58% | -4.28% | [-4.34%, -4.23%] | 1,132 / -4.29% |
| `gap_net < 0` | 3,915 (701) | 50.29% | 50.87% | -4.25% | [-4.71%, -3.82%] | 1,106 / -4.38% |
| `[0, +0.01)` | 78 (72) | 41.03% | 39.74% | -0.75% | [-23.98%, +22.34%] | 18 / -6.62% |
| `[+0.01, +0.02)` | 13 (13) | 15.38% | 38.15% | -61.22% | [-100.00%, -12.61%] | 2 / +29.65% |
| `>= +0.02` | 16 (13) | 50.00% | 42.19% | +13.94% | [-40.60%, +69.22%] | 6 / +11.81% |
| `>= +0.01` pooled | 29 (25) | 34.48% | 40.38% | -17.89% | [-56.55%, +22.19%] | 8 / +15.79% |
| **LowVig.ag ALL (Oct–Nov NBA)** | 218 (64) | 50.00% | 50.55% | -4.05% | [-4.16%, -3.94%] | — |
| LowVig `gap_net < 0` | 209 (64) | 51.20% | 51.13% | -2.85% | [-4.61%, -0.93%] | — |
| LowVig `>= +0.01` pooled | 2 (1) | 50.00% | 44.00% | +9.34% | [9.34%, 9.34%] | — |

---

## 3. H32c — Quoted Spread-Width Penalty
| Sport | Spread Bucket | n (games) | Net ROI | 95% Cluster CI |
|---|---|---:|---:|---|
| NBA | `tight (<= 0.02)` | 35,183 (367) | -3.64% | [-3.71%, -3.57%] |
| NBA | `medium (0.02, 0.05]` | 7,388 (324) | -5.21% | [-5.69%, -4.70%] |
| NBA | `wide (> 0.05)` | 175 (40) | **-20.28%** | **[-34.33%, -8.77%]** |
| NHL | `tight (<= 0.02)` | 8,353 (351) | -3.56% | [-3.67%, -3.43%] |
| NHL | `medium (0.02, 0.05]` | 471 (247) | -12.45% | [-17.81%, -8.25%] |
| NHL | `wide (> 0.05)` | 242 (115) | **-43.11%** | **[-50.47%, -37.59%]** |

---

## 4. Operational Takeaways & Handoffs
1. **Strategy Lab:** Complete closure of blind Kalshi game-line FLB and exact-line sportsbook-gap taker arbitrage on NBA & NHL (joins NCAAB H7/H8/H20/H21 and NBA/NHL props H11/H19). Notably, NBA `F2`/`F3` alt-line locks sit `-1.87 pp` to `-2.04 pp` below executable ask — consistent with SLQ-052 / FBQ-480's `>90c` lock-fade direction (though fading at the opposite-side ask still faces the `~4%` taker tax + longshot spread, so maker execution is required to harvest it).
2. **Bet Placer:** Hard-avoid crossing `> 5c` spreads on NBA and NHL game lines (`-20.3%` NBA, `-43.1%` NHL), generalizing the E1 prop wide-spread rule. Never include NHL `L1 (< 20c)` game-line longshots (`-24.1%`).
3. **Next due forward scorings:** **H23** (leg edge gate `model_p >= side_ask`, due **Dec 25 2026 PT**), **H30 / BP-56** (once Bet Placer runs mid-band SLQ-024 RFQ probes), **H7** (`1H YES F3`, due **Dec 29**), **H28** (Protected YES, due **Jan 1**), **H12** (NFL alt-spread YES, due **Jan 5**), **H27** (live legs vs ask, due **Jan 11**).
