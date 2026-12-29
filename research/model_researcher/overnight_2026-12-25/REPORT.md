# Model Researcher overnight review — Dec 25, 2026 ~1:15 AM PT

Paper/research only. All analyses ran read-only on committed logs/DBs using scratch caches under `/tmp/mr_overnight_20261225`. Zero live daemons, live DBs, bets, or git pushes touched.

---

## Step 1 — Dec 24, 2026 (Christmas Eve) graded results

- **Live fills & ticket settlements (`data/real_kalshi_combos.jsonl`):** **0 Dec 24 fills**, **0 Dec 24 ticket settlements**, **0 rows dated 2026-12-24** (high confidence).
- **Schedule / slate cause:** Christmas Eve had **0 NBA**, **0 NHL**, and **0 NCAAB** games in `research/forward_tracker/log.jsonl` (tip dates `>= Dec 22`: `2026-12-22: 14,277`, `2026-12-23: 11,949`, `2026-12-24: 0`, `2026-12-25: 4,910`) and `quote_time_log`.
- **Only Dec 24 PT graded game:** **NFL Thursday Night Football `26DEC24HOUPHI` (Houston @ Philadelphia)**:
  - `quote_time_log`: **96 newly graded rows** (48 unique tickers × 2 sides across `KXNFLGAME`, `KXNFLSPREAD`, `KXNFLTOTAL`). Served NFL game-line model remained compressed near 0.50 (`model = 0.5000–0.5398`).
  - Earlier already-lost D22 tickets (`D22_P80_100`, `D22_P80_1000`, `D22_LOCK_500`) contained **13 leg occurrences (7 unique tickers, 6 graded binary + 1 unsettled/scalar)** on `26DEC24HOUPHI`: **5/6 hit (83.3%) vs mean ask 81.00%**, all unmodeled (`model_p = None`), zero impact on ticket P&L.
- **CFB / NCAAF (Hawaii Bowl Dec 24):** Not present in `forward_tracker`, `quote_time_log`, or `data/game_lines.db` (`game_lines.db` had only `NFL: 1` event on `2026-12-24`). Bowl shadow model remains not admitted.

---

## Step 2 — All-sport walk-forward OOS & calibration checks

### Forward tracker (`research/forward_tracker/report_2026-12-24.json`)
- **Delta since Dec 24:** **0 new graded legs** (0 Dec 24 games in `log.jsonl`; 452 pending are Dec 25 games not yet started at 1:00 AM PT).
- Totals unchanged: **30,524 graded**, **367 voids** (NBA 341, NHL 26):
  - All: n=30,524 (950g) hit 83.34%, ROI −2.12%
  - NBA: n=13,687 (106g) hit 82.41%, ROI −2.32%
  - NCAAB: n=14,701 (745g) hit 84.33%, ROI −1.97%
  - NHL: n=2,136 (99g) hit 82.40%, ROI −1.92%

### Quote-time log (`492 snapshots`, near-tip `target = 30 min`, both sides)
- **Delta since Dec 24:** **+96 NFL game-line rows (+1 game: `26DEC24HOUPHI`, 30 → 31 games, 7 → 8 dates)**. **0 new NBA, NCAAB, or NHL games.**
- **Model vs Ask Brier (`dB = Brier(model) - Brier(ask)`; positive = model worse, 95% game-clustered bootstrap CI, B=2000):**
  - **NBA:** n=25,901 (104g, 16d) `dB = +0.00412 [+0.00204, +0.00595]` (pre-Dec 19 `+0.00357`, Dec 19+ `+0.00571`)
  - **NCAAB:** n=15,248 (581g, 17d) `dB = +0.01035 [+0.00619, +0.01443]` (pre-Dec 19 `+0.01072`, Dec 19+ `+0.00632`)
  - **NHL:** n=7,105 (98g, 14d) `dB = +0.00317 [+0.00047, +0.00587]` (pre-Dec 19 `+0.00290`, Dec 19+ `+0.00773`, 4g/1d)
  - **NFL:** n=2,863 (31g, 8d) `dB = +0.06643 [+0.04843, +0.08433]` (up from `+0.06341` on Dec 24 after +1 game `HOUPHI`)
  - Every served sport model remains significantly worse than Kalshi ask (high confidence).

### Targeted buckets
- **NBA 95%+ (`model_p >= 0.95`, unchanged — 0 new NBA games):**
  - `KXNBA3PT` n=527 hit 96.58% vs model 97.50% (ask 97.92%)
  - `KXNBAAST` n=430 hit 96.51% vs model 97.13% (ask 97.45%)
  - `KXNBAPTS` n=88 hit 95.45% vs model 96.52% (ask 95.75%)
  - `KXNBAREB` n=216 hit 96.30% vs model 96.54% (ask 96.34%)
  - Mild 0.2–1.1 pp model overconfidence; hit rate sits at or below the ask. No collapse.
- **NFL 80–90%:**
  - **0 new NFL player-prop grades** in forward tracker or quote-time log. The −24.36 pp raw gap (n=184) from MR-68 remains shadow-logging only.
  - NFL game lines (`quote_time_log`, 31g incl. `HOUPHI`): `KXNFLSPREAD NO [80,95)` n=296 hit 87.84% vs ask 87.42% (+0.42 pp); `KXNFLTOTAL NO [80,95)` n=102 hit 84.31% vs ask 88.24% (−3.92 pp); `KXNFLTOTAL YES [80,90)` n=53 hit 83.02% vs ask 85.00% (−1.98 pp).
- **Game lines (NBA / NHL / NCAAB, unchanged — 0 new games):**
  - `KXNBASPREAD NO 90–95` n=353 hit 86.40% vs ask 92.31% (−5.90 pp); `95+` n=652 hit 93.87% vs ask 96.98% (−3.12 pp); `YES 70–80` n=76 −11.79 pp; `KXNBATOTAL NO 70–80` n=190 −6.85 pp.
  - `KXNCAAMBTOTAL YES 80–85` −1.58 pp (n=250); `85–90` −3.14 pp (n=346); `95+` −3.29 pp (n=302).
  - `KXNHLSPREAD NO 85–90` −2.26 pp (n=39); `90–95` −2.56 pp (n=18).
- **CFB/NCAAF:** Not in forward tracker or quote-time log; bowl shadow model remains not admitted.

### Calibration / Rollback Decision
- **No calibration refit and no rollback.** Zero new NBA/NHL/NCAAB/CFB games arrived since Dec 24, and only 1 NFL game (`26DEC24HOUPHI`, 96 rows) arrived. Refitting on essentially identical December data would overfit in-sample rather than improve OOS calibration (high confidence).

---

## Step 3 — MR-79 (Backlog `B-MKT-04`): Early-Listing vs Near-Tip Kalshi Execution & CLV

Preregistered before inspecting outcomes: `PREREG.md` (commit `7fb14bf20`). Script: `mr79_bmkt04_early_vs_close.py`. Raw output: `mr79_results.json`.

### Verdict: **KILLED as early-betting edge / ACTIONABLE TIMING DIAGNOSTIC** (high confidence)
- **0 / 34 cells** pass the positive early-ROI promotion gate.
- **Core finding:** Crossing the ask early (`3–24h pre-tip`) on Kalshi is **strictly worse than waiting until near tip (`5–60 min`) in EVERY sport, market family, ask band, and chronological half** (early `<= Dec 13` and late holdout `>= Dec 16`), even when filtered by our strictly causal served model (`model_age_min >= 0`).

### Counterarguments & Leakage / Mechanism Checks (lead with caveats)
1. **Taker-only scope (not maker):** This tests crossing the ask (taker execution, which governs Kalshi multi-leg combo RFQs and market orders). It does NOT rule out passive **maker** limit orders posted early inside wide spreads (`B-MKT-03`), though early maker orders face pre-tip news adverse selection.
2. **Mechanism is spread compression, not necessarily sharp early pricing:** Early bid-ask spreads average **10.6¢** (late holdout **5.3¢**) vs **1.8¢** near tip. Paying half the wide early spread swamps any hypothetical early-line mispricing.
3. **Selection / survivorship:** Pairing requires a valid ask in both `[180, 1440]` min and `[5, 60]` min; however, `110,246 / 115,157` (95.7%) of all close-quoted legs also had an early quote, so survivorship bias is minimal.
4. **Short calendar span (18 PT dates, Dec 3–24):** Late holdout is 7 PT dates (314 games). While the sign and magnitude are remarkably uniform across every sport and both halves, Kalshi liquidity continues evolving (early spread already narrowed from 14.0¢ in early Dec to 5.3¢ in late Dec).
5. **Zero lookahead verified:** All `H2` model filters enforce `model_age_min_e >= 0` (model generated strictly before the early quote) and evaluate exact Kalshi taker fees `ceil(0.07*a*(1-a)*100)/100`.

### Key OOS Results (paired `n = 68,566`, `911 games`, `18 PT dates`, Dec 3–24, 2026; B=2000 cluster bootstrap)

| Cell | n | games | dates | CLV (ask_C − ask_E) | Spread E→C | dBrier | ROI_E | ROI_C | dROI (E − C) | dROI Date 95% CI | q_BH(dROI) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| **H1_ALL (≥3h vs 5–60m)** | 68,566 | 911 | 18 | −4.841 pp | 10.6¢→1.8¢ | +0.02253 | −12.98% | −4.80% | **−8.18%** | [−11.11%, −4.96%] | <0.0001 |
| **H1_EARLY_HALF (≤Dec 13)** | 41,736 | 597 | 11 | −6.810 pp | 14.0¢→1.8¢ | +0.03354 | −15.91% | −4.77% | **−11.14%** | [−13.79%, −7.42%] | <0.0001 |
| **H1_LATE_HOLDOUT (≥Dec 16)** | 26,830 | 314 | 7 | −1.780 pp | 5.3¢→1.8¢ | +0.00540 | −8.02% | −4.84% | **−3.18%** | [−5.44%, −1.25%] | <0.0001 |
| **H1_E360_LATE (≥6h, ≥Dec 16)** | 21,704 | 272 | 7 | −2.125 pp | 6.0¢→1.8¢ | +0.00644 | −8.61% | −4.84% | **−3.77%** | [−5.95%, −1.70%] | <0.0001 |
| **H2_EDGE_GE03_ALL** | 3,769 | 479 | 17 | −0.505 pp | 3.1¢→1.6¢ | +0.00024 | −4.24% | −3.30% | **−0.94%** | [−1.60%, −0.21%] | 0.0136 |
| **H2_EDGE_GE03_LATE** | 1,172 | 108 | 6 | −0.345 pp | 2.7¢→1.6¢ | +0.00015 | −1.31% | −0.65% | −0.66% | [−2.70%, +1.51%] | 0.5640 |
| **H2_EDGE_GE05_ALL** | 2,602 | 427 | 17 | −0.571 pp | 3.1¢→1.5¢ | −0.00020 | −3.04% | −1.93% | **−1.10%** | [−1.93%, −0.24%] | 0.0164 |
| **H2_EDGE_GE03_ASK80_ALL** | 510 | 177 | 17 | −0.492 pp | 3.8¢→1.8¢ | +0.00146 | −0.17% | +0.34% | **−0.51%** | [−0.76%, −0.22%] | 0.0025 |
| **H2_EDGE_GE03_ASK80_LATE** | 142 | 42 | 6 | −0.690 pp | 3.4¢→1.7¢ | −0.00102 | +2.41% | +3.17% | −0.75% | [−0.89%, +0.00%] | 0.0776 |
| H3_NBA_prop_LATE | 12,594 | 56 | 6 | −1.429 pp | 5.0¢→2.2¢ | +0.00450 | −7.73% | −5.20% | **−2.53%** | [−4.66%, −0.66%] | <0.0001 |
| H3_NBA_game_line_LATE | 7,085 | 56 | 6 | −1.503 pp | 4.4¢→1.4¢ | +0.00540 | −7.04% | −4.31% | **−2.73%** | [−5.30%, −0.68%] | <0.0001 |
| H3_NCAAB_game_line_LATE | 3,199 | 221 | 6 | −5.464 pp | 13.0¢→2.1¢ | +0.01303 | −14.70% | −5.23% | **−9.47%** | [−11.73%, −1.17%] | <0.0001 |
| H3_NHL_prop_LATE | 2,724 | 33 | 5 | −0.481 pp | 2.5¢→1.5¢ | +0.00262 | −5.30% | −4.43% | **−0.86%** | [−1.55%, −0.21%] | 0.0036 |
| H3_NHL_game_line_LATE | 946 | 34 | 5 | −0.299 pp | 1.6¢→1.0¢ | +0.00081 | −4.69% | −4.12% | **−0.57%** | [−0.74%, −0.23%] | <0.0001 |
| H3_NFL_game_line_LATE | 282 | 3 | 3 | −0.113 pp | 1.3¢→1.0¢ | +0.00135 | −4.21% | −4.01% | **−0.20%** | [−0.32%, −0.02%] | <0.0001 |
| H3_ASK_80_99_LATE | 6,052 | 234 | 7 | −1.735 pp | 6.6¢→2.0¢ | +0.00679 | −4.02% | −2.22% | **−1.80%** | [−3.24%, −0.58%] | 0.0047 |

### Actionable Execution Takeaway
- **Do NOT cross Kalshi asks 3–24h early** (especially on NCAAB game lines, NBA props/game lines, and ≥80¢ alt-line parlay rungs). Waiting until **5–60 min pre-tip** saves **~1.8–9.5% ROI per leg** in late-December market conditions purely by avoiding wide early spreads, and compounds dramatically on multi-leg combos.
