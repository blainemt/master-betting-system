# Sweep 4 / 4b Confirmation Findings: H7 (NCAAB FLB), H8 (Kalshi vs Devigged DraftKings), H4 (Time-to-Tip Drift) — Dec 1–14, 2026 PT

- **Scored:** Wednesday, December 23, 2026, ~8:00 AM PT (America/Los_Angeles).
- **Preregs (frozen Dec 1, 2026 before any game in the window settled):**
  - `research/market_scout/prereg_2026-12-01_sweep4_ncaab.md` (H7, H8)
  - `research/market_scout/prereg_2026-12-01_sweep4b_H4_drift_addendum.md` (H4)
- **Script:** `research/market_scout/sweep4_H4_H7_H8_score.py` (read-only on all sources; paper only; no orders).
- **Output JSON:** `research/market_scout/sweep4_H4_H7_H8_results_2026-12-01_2026-12-14.json`.
- **Forward holdout untouched:** Games tipping Dec 15–28, 2026 PT were NOT read or scored here (reserved for forward testing per prereg).

## 1. Sample & Settlement Integrity
- **Window:** Games tipping Dec 1–14, 2026 PT (`2026-12-01T08:00Z` to `2026-12-15T08:00Z`).
- **Coverage:** **572** games in window, **26,332** tickers captured in `research/ncaab/capture/quotes.jsonl`.
  - Close snapshot **C** (`[tip − 45m, tip − 2m]`): **22,982** markets (**526** games).
  - Early snapshot **E** (`[tip − 8h, tip − 4h]`): **23,617** markets.
  - Both **E & C**: **22,214** markets (**525** settled games).
- **Settlements:** **8,014** settled directly from cached Kalshi official results (`results.jsonl` / `sweep17_settlements.jsonl`), **14,968** via ESPN final-score fallback (`data/cbb/games.parquet`).
- **Cross-check (Kalshi vs ESPN):** **8,014 / 8,014 (100.00% agreement, 0 disagreements, 0 scalar/voids)**.
- **One-sided quotes dropped** (`ask <= 0` or `ask >= 1`): 215 YES, 1,326 NO. All ROI figures use **1-contract exact cent-rounded Kalshi taker fee** `ceil_to_cent(0.07*p*(1-p))` (C=100 unrounded also reported); 95% CIs are **event-clustered bootstraps** (2,000 reps, seed `20261201`).

---

## 2. H7 — Fee-Adjusted Favorite-Longshot Bias on NCAAB (All 7 Series)

### Pooled across all families (44,423 executable ticker-sides, 526 games)
Every single bucket on both YES and NO is **negative ROI after fees**:

| Side | Bucket | n sides | Games | Hit % | Mean Ask | ROI (1c) | 95% CI (1c) | ROI (C=100) | Half 1 / Half 2 | Conf |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| YES | L1 (<0.10) | 4,258 | 526 | 3.3% | 5.8% | **−51.94%** | [−64.28%, −39.01%] | −47.11% | −61.85% / −41.73% | low |
| YES | L2 (0.10–0.25) | 4,421 | 519 | 12.7% | 15.9% | **−26.23%** | [−35.34%, −16.58%] | −24.35% | −33.92% / −17.64% | low |
| YES | M (0.25–0.75) | 9,411 | 525 | 46.0% | 47.6% | **−7.22%** | [−12.35%, −1.97%] | −6.48% | −11.27% / −2.80% | low |
| YES | F2 (0.75–0.90) | 2,209 | 523 | 80.9% | 82.4% | **−3.57%** | [−6.77%, −0.46%] | −3.00% | −6.36% / −0.78% | low |
| YES | F3 (0.90–0.95) | 1,177 | 501 | 91.8% | 92.3% | **−1.54%** | [−4.24%, +0.80%] | −1.00% | −3.50% / +0.40% | low |
| YES | F4 (≥0.95) | 1,291 | 321 | 93.9% | 97.5% | **−4.68%** | [−8.22%, −1.91%] | −3.87% | −6.73% / −2.34% | low |
| NO | L1 (<0.10) | 1,779 | 475 | 3.7% | 7.0% | **−53.70%** | [−69.20%, −37.01%] | −50.30% | −48.38% / −58.52% | low |
| NO | L2 (0.10–0.25) | 2,490 | 522 | 14.9% | 16.7% | **−18.05%** | [−29.94%, −5.02%] | −15.97% | −12.05% / −24.65% | low |
| NO | M (0.25–0.75) | 9,216 | 525 | 50.9% | 51.0% | **−4.03%** | [−8.96%, +0.73%] | −3.32% | −0.47% / −7.89% | low |
| NO | F2 (0.75–0.90) | 3,607 | 526 | 82.3% | 82.6% | **−2.05%** | [−4.44%, +0.14%] | −1.51% | −0.55% / −3.67% | low |
| NO | F3 (0.90–0.95) | 1,778 | 519 | 91.1% | 92.2% | **−2.25%** | [−4.16%, −0.55%] | −1.73% | −1.47% / −3.05% | low |
| NO | F4 (≥0.95) | 2,786 | 522 | 96.2% | 97.4% | **−2.21%** | [−3.38%, −1.14%] | −1.39% | −2.45% / −2.02% | low |

### Family breakdown (48 family × side × bucket cells)
- **0 / 48 cells** reached `high` confidence.
- **1 / 48 cells** reached `medium` confidence: **`1H YES F3 (0.90–0.95)`** — `n = 122` sides / `107` games, hit **97.5%** (119/122) vs 92.3% ask, ROI **+4.58%** `[+1.28%, +7.18%]` (C=100: +5.15%), halves **+3.65% / +5.48%**.
  - *Multiple-testing caveat:* 1 medium-confidence positive cell out of 48 is consistent with chance. Do NOT promote as a rule; treat only as a candidate to forward-test on the untouched **Dec 15–28, 2026 PT** window (due on or after Dec 29 PT).
- **Notable low-n cell:** `GAME F4 (≥0.95)` went **75 / 75 (100.0%)** on both YES (heavy fav ML, ROI +1.47% `[+1.16%, +1.78%]`, ask 97.5%) and NO (same 75 games' underdog NO, +1.52% `[+1.19%, +1.83%]`). Confidence: **low** (`n = 75 < 100` bar; 0 upsets in 75 games has ~15% probability at true 97.5%, and just 2 upsets flips ROI negative).
- **Worst family:** `TEAM TOTAL` YES F4 (≥0.95) hit only **92.7%** vs 98.0% ask (**−6.42%** `[−12.29%, −1.36%]`, `n = 382` / 77 games); YES L2 hit 8.9% vs 15.4% ask (**−46.73%**).
- **H7 verdict:** **NO CONFIRMED POSITIVE EDGE** across NCAAB game lines, spreads/totals, 1H, or team totals at the ask after fees (replicates H20c). Longshots (<25¢) and TEAM TOTAL YES are severe fee/overpricing traps.

---

## 3. H8 — Kalshi vs Devigged DraftKings at the Exact Same Line (within 60 min before C)

- **Matched markets:** **1,400** exact-line matches (**1,399** executable YES and NO sides across **495** games: 947 moneyline, 240 exact-line spread, 212 exact-line total; 404 main-line markets lacked an `observed_pregame` DraftKings fetch within 60 min before C).
- **DraftKings calibration:** `mean(hit − DK power fair p)` = **−0.11 pp** on YES (**+0.11 pp** on NO; **0.00 pp** on moneyline). DraftKings is well-calibrated.
- **Mean gap after fees (`DK_fair − (ask + fee)`):** **−2.42¢** (YES), **−2.17¢** (NO).
- **Rule V (`gap ≥ +2¢`, power devig primary):**
  - **YES:** `n = 4` sides / 4 games → **0/4 hits, ROI −100.00%** (control `gap ≤ −2¢`: `n = 891` / 460 games, ROI **−5.53%** `[−11.07%, −0.24%]`).
  - **NO:** `n = 5` sides / 5 games → **0/5 hits, ROI −100.00%** (control: `n = 793` / 451 games, ROI **−3.25%** `[−9.73%, +2.88%]`).
  - **Shin & proportional diagnostics:** identical conclusion (Shin: 0/5 YES, 0/5 NO; Proportional: 0/6 YES, 0/7 NO). Exact-line spreads had **0** Rule V triggers across 240 games.
- **H8 verdict:** **DEAD / NO EDGE** (low confidence on Rule V ROI due to `n = 4–5`; **high** practical confidence that ≥2¢ exact-line Kalshi vs DraftKings gaps essentially do not exist near tip after fees — occurring on <0.4% of sides and losing 0/9).

---

## 4. H4 — Time-to-Tip Drift (`E [tip−8h, tip−4h]` → `C [tip−45m, tip−2m]`)

### Drift sizes (22,214 settled markets, 525 games)
| Family | n markets | Mean `|mid_C − mid_E|` | Share `≥ 3¢` |
|---|---:|---:|---:|
| GAME | 1,046 | 0.89¢ | 7.6% |
| SPREAD/TOTAL | 15,679 | 1.70¢ | 17.9% |
| 1H | 3,599 | 2.78¢ | 25.5% |
| TEAM TOTAL | 1,890 | 4.82¢ | 39.6% |

- **Wide spread at E (`≥ 6¢`, `n = 5,871`) vs narrow (`< 6¢`, `n = 16,343`):** mean `|drift|` = **3.97¢** (33.9% `≥ 3¢`) vs **1.43¢** (15.7% `≥ 3¢`) — wide early markets move **2.8×** more.

### Trading rules (YES and NO scored separately, after 1c fees)
| Side | Rule | n sides | Games | ROI (1c) | 95% CI | Half 1 / Half 2 | Conf |
|---|---|---:|---:|---:|---:|---:|---|
| YES | **D** (buy C, drift `≥ +3¢`) | 2,393 | 322 | **−3.51%** | [−10.00%, +2.66%] | −7.1% / +0.2% | low |
| YES | All C baseline | 22,001 | 525 | **−8.45%** | [−11.80%, −5.05%] | −11.9% / −4.8% | low |
| YES | **D − All C** (paired) | — | 525 | **+4.94%** | [−0.56%, +10.39%] | — | low |
| YES | **Ex** (clairvoyant E upper bound) | 2,404 | 322 | **−1.59%** | [−8.44%, +4.91%] | −7.3% / +4.6% | low |
| YES | **Ex − D** (early entry value) | — | 322 | **+1.92%** | [+0.81%, +3.02%] | — | — |
| NO | **D** (buy C, drift `≥ +3¢`) | 1,869 | 289 | **−3.68%** | [−10.59%, +2.78%] | +2.9% / −11.2% | low |
| NO | All C baseline | 20,986 | 525 | **−3.69%** | [−6.22%, −1.15%] | −1.7% / −5.7% | low |
| NO | **D − All C** (paired) | — | 525 | **+0.01%** | [−6.05%, +5.83%] | — | low |
| NO | **Ex** (clairvoyant E upper bound) | 1,784 | 289 | **−1.16%** | [−8.70%, +6.16%] | +6.6% / −9.1% | low |
| NO | **Ex − D** (early entry value) | — | 289 | **+2.52%** | [+1.25%, +3.80%] | — | — |

- **Bucket-matched `D − All C`:** No bucket on either YES or NO clears CI > 0 (best is YES F3 at +1.30% `[−2.56%, +4.68%]`, `D − All C = +2.89%` `[−1.23%, +6.54%]`, low conf).
- **H4 verdict (answers Blaine's Nov 25 order on early entry vs close):**
  1. **Steam-chasing at close (`D`) is NO EDGE** (−3.51% YES, −3.68% NO after fees).
  2. **Early entry saves +1.92% to +2.52% ROI vs chasing at close (`Ex − D`)** with tight positive CIs (`[+0.81%, +3.02%]` YES, `[+1.25%, +3.80%]` NO). However, **even clairvoyant early entry (`Ex`) still has negative point-estimate ROI** (−1.59% YES / −1.16% NO) because early spreads + taker fees exceed the average steam move. Early entry only helps when paired with a real model edge that clears the wider early spread.

---

## 5. Handoffs
- **Edge Scout (LEADERBOARD.md / NEGATIVE_RESULTS.md):** Log Sweep 4 / 4b Dec 1–14 confirmation results: **H7** no confirmed edge (0/48 high, 1/48 medium `1H YES F3` +4.58% `n=122` held for Dec 15–28 forward test), **H8** DEAD (exact-line DK vs Kalshi ≥2¢ gaps near tip almost never exist, 0/9 hits), **H4** NO EDGE (steam-chasing −3.5%/−3.7%; clairvoyant early entry `Ex` still −1.6%/−1.2%, though `Ex − D = +1.9% to +2.5%`).
- **Strategy Lab & Bet Placer:** Avoid blind NCAAB longshots (<25¢: −26% to −54% ROI) and `TEAM TOTAL YES` (−6.4% at ≥95¢). Do not expect exact-line NCAAB DK gaps near tip. If a validated model signal exists, entering early before ≥3¢ steam saves ~2% ROI vs chasing at close, provided the early spread is narrow (<6¢).
- **Next forward check (if needed):** Score `1H YES F3` (and `GAME F4`) on untouched Dec 15–28, 2026 PT data on or after Dec 29, 2026 PT.
