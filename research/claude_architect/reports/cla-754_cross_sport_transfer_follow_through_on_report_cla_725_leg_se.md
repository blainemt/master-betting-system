# CLA-754 — Cross-sport transfer of CLA-725 (leg selection after a move: re-read, width, lead time, anchors), pass 2

- **Worker:** Claude Architect, worker 3. Written 2026-12-28, 09:12–09:45 AM PT. Research, specification and an unexecuted prototype only.
- **Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. No other sport appears anywhere. NCAAB stays off Kalshi tickets, and by default off Dabble too.
- **Builds on:** CLA-725 `lsr725_v1` (R1–R10). CLA-725 measured everything on Kalshi tracker legs in **NBA, NHL and NCAAB only** (§11 listed NFL/NCAAF/MLB drift and *PROT-book drift as not verified). **None of CLA-725's tests is re-run here.** This pass asks whether its four claims hold in the other sports and in *PROT books:
  1. after a move, the current price is calibrated and the build price is not (R1);
  2. there is no momentum or reversion term, β = 0 (R2);
  3. a wide book at build is a price problem that fixes itself by tip (R3);
  4. early builds create more swap work (R4), and anchors need a bench (R6/R7).
- **Labels:** **[M]** measured in this run. **[V]** read from a repo file or an earlier report. **[H]** a design choice of mine. **[U]** not verified.
- **What ran:** inline `jq` only. `python3 -c` needed approval in this runner, so `CLA-754_scripts/lsr754_reread.py` is **unexecuted**. No SQLite database (including `odds_hist.db`) or `-wal`/`-shm` file was opened. No production file was edited. No order, RFQ, API call, daemon or git write was made. **No Dec 27+ outcome was read**: every graded game has a Pacific date of Dec 26 or earlier, and the pool snapshots (Dec 26 19:19 → Dec 28 08:52 PT) were read for prices and start times only.

---

## 0. Verdict (read this first)

1. **R1 and R2 transfer to every sport with data. Judge each leg on the current price. Never weight the build price.** [M]
   - Panel: DraftKings (DK) or Odds API open and close lines for **3,891 games** with final scores: NBA 447, NHL 317, NFL 802 (2024–26), NCAAB 2,065 and NCAAF 260. Winning-side YES legs are the close favourite whenever either price is 70% or more (1,888 legs).
   - **Pooled over all five sports, the close is calibrated in every move bucket.** Hit minus close was +1.2, −1.1, +1.4, −0.5 and +3.2 pp (SE 4.4, 3.3, 1.0, 2.3, 2.2).
   - **The open misses on the side of the move.** Hit minus open was −7.4, −4.4, +1.4, +2.9 and **+17.6** pp. That is the same signature CLA-725 found on Kalshi (−4.0 build vs +2.5 last for NBA/NHL fallers).
   - β (weight on open minus close), fitted walk-forward per sport: none is significant (|z| ≤ 1.3). Walk-forward Brier with β is **no better than close-only in any sport** (NBA 0.2213 vs 0.2208, NCAAB 0.1704 vs 0.1702, NCAAF 0.1844 vs 0.1833, NFL 0.2099 vs 0.2095, NHL 0.2319 vs 0.2310).
2. **Tail-total boosters: measure the cushion from the current total, not the build total. This is the biggest leg-level effect in this pass.** [M]
   - Leg: NO Over (total + 1.5σ), with σ the sport's close-residual SD: NBA 17.7, NCAAB 16.9, NCAAF 14.9, NFL 12.9 and NHL 2.45.
   - **Measured from the close, the miss rate is flat across move direction**: 7.3% (total fell ≥ 1.5 pts; NHL 0.5), 6.6% flat and 7.6% risen (n 1,244 / 1,663 / 984).
   - **Measured from the open after the total rose, the miss rate is 11.8%**, against 6.6% for flat games (z 4.3). That is 41 extra misses in 984 games, and it holds in both date halves (H1 8.1% → 12.0%; H2 7.2% → 11.6%).
   - It holds in every sport: NBA 6.7 → 12.5%, NCAAB 7.2 → 10.2%, NCAAF 11.1 → 18.1%, NFL 8.3 → 14.0% and NHL 5.6 → 11.1%.
   - The mirror holds for under-tails after a fall: 15.1% (close) vs 22.3% (open) at 1σ.
   - **Games that moved are not more volatile.** z-scored residual SD was 1.003 for moved games and 0.997 for flat ones; two-sided 1.5σ tails 12.5% vs 13.0%. **So no extra haircut is needed beyond the re-read.**
3. **R3 does not transfer to *PROT books. A third to a half of wide *PROT books are still wide near tip.** [M]
   - CLA-725: only 3.6% of 5c+ standard NBA/NHL Kalshi books were still 5c+ at their last quote.
   - In this run's 92 pool builds, 5c+ *PROT books still 5c+ at their last listed quote (median 0.3 h before tip for NBA, 0.15 h for NFL): **NBA 30.9% (n 262), NFL 47.5% (n 120)**.
   - Rule X4: a 5c+ *PROT leg at build is not counted toward rung feasibility until a re-read shows it under 5c. The bench carries a **different player's** anchor.
4. **NFL book drift is back-loaded, unlike NBA/NHL.** [M] Odds API paths, 823 games 2024–26. Share of games whose total moves ≥ 1 pt by close, measured from each lead:

   | Lead | T−24 h | T−12 h | T−8 h | T−3 h | T−1 h |
   |---|---:|---:|---:|---:|---:|
   | Total moved ≥ 1 pt | 34.8% | 32.8% | 31.2% | 23.5% | 13.7% |
   | Spread moved ≥ 1 pt | 21.5% | 19.4% | 19.1% | 13.7% | 6.6% |

   - In NBA/NHL (CLA-725), the floor-loss rate roughly halves inside 8 h. **In NFL, 8 h buys almost nothing (31.2% vs 32.8%); the gain is inside 3 h**, around inactives and weather.
   - Rule X5: NFL re-read after inactives (T−75 min or later). Bench ≥ 20% for any NFL build made before T−90 min.
5. **Anchor loss needs a bench: 9–28% of NBA *PROT ≥ 96c anchors lose 96c or leave the pool before tip.** [M]
   - The rate is highest for builds more than 12 h out: 28.1% (n 32), against 17.9% inside 8 h (n 28) and 9.1% at 8–12 h (n 11).
   - Counting only legs still listed, 17.7% of 62 anchors fell under 96c.
   - Rule X6: one spare anchor (a different player) per three anchors for builds more than 12 h out.
6. **NCAAB DK lines echo CLA-725's Kalshi finding, but not significantly.** [M] DK NCAAB favourites that fell 2–5 pp hit 2.9 pp under their close (SE 4.0). NCAAB stays off Kalshi.
7. **MLB has no testable data on disk** (off-season; the only line history is in a SQLite DB this brief forbids). It inherits X1–X3 by default, with a mandatory re-read after the lineup and the probable pitcher are confirmed (§5.6).
8. **Nothing is promoted.** X1–X3 are integrity rules on the calibrated price. X4–X6 are operational. No alpha claim reaches t 3 (§9).

---

## 1. What this pass adds

| CLA-725 claim | Evidence in CLA-725 | This pass (new data) |
|---|---|---|
| R1: last price calibrated, build price not | Kalshi tracker NBA/NHL/NCAAB, 12,928 legs | **DK/Odds API open→close, 5 sports, 3,891 games** (§3.1) and the tail-booster version (§3.3) |
| R2: β = 0 | Kalshi NBA/NHL and NCAAB walk-forward | **Walk-forward β per sport on moneylines; OLS β on totals and margins** (§3.2) |
| R3: wide books tighten (3.6% stay wide) | Standard NBA/NHL books only | ***PROT books, NBA and NFL**, from 92 pool builds (§3.5) |
| R4: early builds lose the floor more | NBA/NHL Kalshi, 7.7% vs 16.7% | **NFL book path by lead (§3.6); *PROT floor and anchor loss by lead (§3.5)** |
| — | — | **Volatility after a move** (needed for booster σ; §3.4) |

---

## 2. Data, splits and leakage control

| Source | Rows | Use |
|---|---:|---|
| `data/raw/nba_v2/summary/*.json` + `data/raw/grading/espn_nba_*.json` | 447 NBA games (Oct 20–Dec 26), de-duplicated by event | DK open/close moneyline, spread and total (`pickcenter[0]`), final score |
| `data/raw/grading/espn_nhl_*.json` | 317 NHL games (Oct 28–Dec 26) | Same fields |
| `CLA-594_scripts/nfl_lines_v2.jsonl` [V] | 802 NFL games with scores (Sep 2024–Dec 20, 2026); 823 paths | Odds API consensus: `ph_o`/`ph_c` (no-vig home), spread and total, first and last snapshot; `path` = [hours to kick, spread, total] |
| `CLA-044_scripts/analysis_2027.jsonl` [V] | 2,065 lined NCAAB games (Nov 1–Dec 23) | DK open/close (`ph_open`, `ph_prop`, `sp_h_open`, `spread`, `tot_open`, `ou`) |
| `data/raw/cfb/games.jsonl` | 260 NCAAF games (Oct 27–Nov 28; no bowls) | DK open/close moneyline, spread and total |
| `data/prewarm_pool/pool_2026*.json` → `CLA-754_scripts/poolsnap754.jsonl` | 92 builds, 25,530 leg rows (Dec 26 19:19 → Dec 28 08:52 PT) | Kalshi ask/bid per build, `start_utc`, `start_source`, `protected`; **no outcomes** |

- **Unified table:** `CLA-754_scripts/gl754.jsonl` (3,891 games). Fields: `sp`, `ev`, `d` (Pacific date), `hs`, `as`, `pho`/`phc` (no-vig home probability, open/close), `sho`/`shc` (home spread line), `to`/`tc` (total open/close) and `src`.
- **No-vig method:** proportional, q_home ÷ (q_home + q_away). NFL rows arrive already de-vigged [V CLA-594].
- **What "open" means:** for DK this is the first posted DK line, usually days ahead. For NFL it is the first Odds API snapshot, often weeks or months ahead (the median first snapshot is far earlier than any Kalshi build). **So the open is an "early build" analog, not a T−8 h build.** The direction of the result doesn't depend on this; the size of the open-side miss does.
- **Seal:** every game with a Pacific date of Dec 27 or later was dropped before any outcome was touched. The pool snapshots contain no outcomes.
- **Walk-forward:** the β fit for date D uses only dates before D, on an expanding window. Scoring starts at the 30th percentile of each sport's dates.
- **Clustering:** one leg per game, so the binomial SE is used. Date-level clustering would widen the NFL SEs slightly (16 games per week).
- **Kalshi pool caveat:** the pool is a selected list, and legs leave it for reasons other than price (filters, caps). "Fell below the floor" counts only legs still listed: a **lower bound**. "Fell or dropped" counts every leg that left the pool more than 30 min before start: an **upper bound**.

---

## 3. Findings

### 3.1 X1 — Winning-side YES legs: the close is calibrated, the open is not [M]

Close favourite, legs with open or close ≥ 0.70, ties dropped. Move = close prob − open prob of the same team.

**Pooled, all five sports (1,888 legs):**

| Move | Legs | Hit − open (pp) | **Hit − close** (pp) | SE | Brier open / close |
|---|---:|---:|---:|---:|---|
| down ≥ 5 pp | 110 | −7.4 | **+1.2** | 4.4 | 0.2118 / 0.2061 |
| down 2–5 | 170 | −4.4 | **−1.1** | 3.3 | 0.1758 / 0.1739 |
| flat (±2) | 976 | +1.4 | **+1.4** | 1.0 | 0.0922 / 0.0922 |
| up 2–5 | 304 | +2.9 | **−0.5** | 2.3 | 0.1481 / 0.1473 |
| up ≥ 5 | 328 | +17.6 | **+3.2** | 2.2 | 0.1898 / 0.1492 |

Excluding NFL (whose "open" is season-ahead; 1,565 legs), the close column reads +1.7, −1.9, +1.2, +0.6 and +4.8 (SE 5.4, 3.4, 1.0, 2.3, 3.4). The open column reads −5.9, −5.1, +1.3, +4.0 and +13.7.

**By sport (hit − close, pp; SE in brackets; n):**

| Sport | down ≥ 5 | down 2–5 | flat | up 2–5 | up ≥ 5 |
|---|---|---|---|---|---|
| NBA | +5.0 (10.8; 16) | −6.3 (10.7; 19) | −6.0 (5.4; 69) | +3.1 (5.9; 41) | +3.6 (6.8; 35) |
| NCAAB | −0.2 (7.1; 42) | −2.9 (4.0; 116) | +1.9 (1.0; 820) | +0.4 (2.7; 186) | +3.5 (5.1; 59) |
| NCAAF | +3.4 (12.1; 14) | +4.0 (8.2; 22) | +1.8 (5.5; 41) | −3.4 (7.1; 33) | +6.2 (6.8; 27) |
| NFL | +0.3 (7.7; 38) | +9.5 (11.6; 11) | +5.6 (6.5; 34) | −8.6 (7.7; 37) | +2.3 (2.8; 203) |
| NHL | — (0) | n 2 | −6.5 (13.6; 12) | n 7 | n 4 |

- **Every by-sport cell is within 2 SE of zero against the close.** Against the open, the up ≥ 5 cells are +14.8 (NBA), +10.7 (NCAAB), +16.0 (NCAAF) and +20.0 (NFL); the down ≥ 5 cells are −2.2, −7.5, −5.5 and −10.1.
- **NHL hardly ever produces a ≥ 70% moneyline favourite** (25 legs), so NHL winning-side YES legs above 85c are mostly spread NO / team-total legs. NHL's transfer evidence is the tail-total test (§3.3) and CLA-725's tracker.
- The flat-bucket +1.4 pp (SE 1.0), driven by NCAAB +1.9 (SE 1.0), is the usual favourite–longshot tilt of proportional de-vig. It is not a move effect, and CLA-552/555 already cover it [V].
- The big-riser close cell is +3.2 (SE 2.2). That is the **opposite** sign to CLA-725's Kalshi up ≥ 5c cell (−4.6, SE 4.8). Neither is significant. **So no rule rewards or punishes a big riser beyond its current price.**

**Floor re-check analog (0.80 floor on the moneyline):**

| Sport | Stayed ≥ 0.80: n, hit − close | Fell below 0.80: n, hit − close | Rose into 0.80: n, hit − close |
|---|---|---|---|
| NBA | 45, +6.1 (4.2) | 7, −5.9 (17.1) | 11, −1.0 (11.6) |
| NCAAB | 780, +2.3 (0.8) | 21, −6.7 (9.9) | 40, −2.2 (6.3) |
| NCAAF | 56, −3.5 (4.9) | 6, +7.2 (15.2) | 12, +7.6 (8.0) |
| NFL | 17, +2.9 (7.8) | 7, −4.2 (17.1) | 64, +5.8 (3.6) |

Fallers hit 71–83% against 84–94% for stayers in all four sports, as in CLA-725 (88.9% vs 93.3%). NCAAF shows no gap (83.3% vs 83.9%). The cells are tiny. **This supports R1's direction; it does not add power.**

### 3.2 X1/R2 — β is zero in every sport [M]

**Moneyline, p = p_close + β·(p_open − p_close), expanding-window walk-forward:**

| Sport | Legs (all) | β full sample (SE) | WF days / legs | WF β range | Brier close | Brier open | **Brier with β** | ≥ 0.80 legs: n, hit, mean close |
|---|---:|---:|---|---|---:|---:|---:|---|
| NBA | 447 | +0.25 (0.35) | 45 / 308 | −0.25 … +0.37 | 0.2208 | 0.2197 | 0.2213 | 38, 0.842, 0.845 |
| NCAAB | 2,065 | +0.05 (0.25) | 38 / 1,477 | +0.04 … +0.40 | 0.1702 | 0.1715 | 0.1704 | 510, 0.926, 0.907 |
| NCAAF | 260 | +0.49 (0.38) | 17 / 244 | +0.05 … +1.02 | 0.1833 | 0.1834 | 0.1844 | 64, 0.859, 0.868 |
| NFL | 799 | −0.16 (0.12) | 124 / 558 | −0.35 … −0.15 | 0.2095 | 0.2320 | 0.2099 | 66, 0.894, 0.850 |
| NHL | 317 | −0.89 (0.88) | 31 / 239 | −2.90 … −1.12 | 0.2310 | 0.2334 | 0.2319 | 0 |

**Totals and margins, OLS of (result − close) on (close − open):**

| Sport | Total β (SE, z) | Margin β (SE, z) | Close bias, total / margin (pts) |
|---|---|---|---|
| NBA | +0.38 (0.24, 1.6) | −0.14 (0.26, −0.5) | −0.5 / −0.5 |
| NCAAB | −0.03 (0.13, −0.3) | −0.03 (0.09, −0.4) | +0.2 / −0.2 |
| NCAAF | +0.37 (0.26, 1.5) | −0.48 (0.30, −1.6) | +0.1 / −1.0 |
| NFL | +0.05 (0.14, 0.3) | +0.26 (0.10, **2.6**) | +1.3 / +0.3 |
| NHL | +0.29 (0.33, 0.9) | n/a (the puck line is ±1.5) | +0.2 / — |

- **The inverse-variance pooled total β is +0.10 (SE 0.08, z 1.2).** Null.
- **NFL margin β +0.26 (z 2.6) is the only nominal hit in 14 β cells.** Bonferroni needs |z| ≥ 2.9. It also has the opposite sign to NFL's moneyline β (−0.16), and its "open" is a season-ahead line. **It is logged as a shadow lead (S754-1), not a rule.**
- NBA's walk-forward Brier with the open alone (0.2197) slightly beats the close (0.2208) on 308 legs. That is a 0.001 gap and not significant. In the ≥ 0.80 band, the close is calibrated (0.842 hit vs 0.845).

### 3.3 X2 — Tail-total boosters: cushion from the current total [M]

Booster leg: NO Over (line + kσ). A "miss" is total > line + kσ. Move buckets: total moved ≥ 1.5 pts down or up (NHL 0.5 goals), otherwise flat.

**1.5σ over-tail miss rate (%), anchored on close vs open:**

| Sport | Down: n, close / open | Flat: n, close / open | **Up: n, close / open** |
|---|---|---|---|
| NBA | 161, 6.8 / 5.0 | 182, 3.8 / 4.4 | 104, 6.7 / **12.5** |
| NCAAB | 603, 7.6 / 6.0 | 865, 6.0 / 6.0 | 597, 7.2 / **10.2** |
| NCAAF | 84, 4.8 / 1.2 | 104, 9.6 / 8.7 | 72, 11.1 / **18.1** |
| NFL | 358, 8.1 / 5.3 | 251, 8.0 / 7.6 | 193, 8.3 / **14.0** |
| NHL | 38, 2.6 / 2.6 | 261, 8.0 / 8.0 | 18, 5.6 / **11.1** |
| **Pooled** | 1,244, **7.3** / 5.2 | 1,663, **6.6** / 6.6 | 984, **7.6** / **11.8** |

At 1σ the over-tail reads 18.3 (close) vs 22.1 (open) for NBA risers, 15.2 / 18.9 for NCAAB, 23.6 / 29.2 for NCAAF, 19.2 / 29.5 for NFL and 27.8 / 38.9 for NHL.

**The 1σ under-tail mirrors it after a fall** (close / open): NBA 16.1 / 25.5, NCAAB 14.4 / 20.4, NCAAF 16.7 / 28.6, NFL 14.8 / 21.5, NHL 21.1 / 31.6. Pooled: **15.1 / 22.3**.

**Stability, up-movers by date half (each sport split at its median date):** H1 8.1% (close) vs 12.0% (open), 18 extra misses in 459 games. H2 7.2% vs 11.6%, 23 extra misses in 525 games.

Reading:

- **Part of this is mechanical.** When the total rises, an open-anchored strike sits closer to the new total, so it must miss more often. **The empirical content is the close column, which is flat:** 7.3 / 6.6 / 7.6 (up minus flat +1.0 pp, z 1.0). The current total carries all the information. Nothing in the size or direction of the move adds tail risk.
- **For a Kalshi booster the strike is fixed, so "anchoring on the open" is exactly what a stale build does.** The leg's true miss probability is set by the strike's distance from the *current* total. A total that rises 1.5+ points after build turns a 93% booster into an 88% one, which is the scale of a two-rung slip.
- Applies to Kalshi tail-total NO boosters (NBA, NHL, NFL, NCAAF) and to Dabble totals whose line didn't move while the market did (§4.5).

### 3.4 X3 — Moved games are not more volatile [M]

| Group | Games | SD of (total − close) ÷ σ | Two-sided \|z\| > 1.5 (SE) |
|---|---:|---:|---:|
| Moved (≥ 1.5 pts; NHL 0.5) | 2,228 | 1.003 | 12.5% (0.7) |
| Flat | 1,663 | 0.997 | 13.0% (0.8) |

By sport, moved/flat SD: NBA 1.017/0.977, NCAAB 1.015/0.978, NCAAF 0.952/1.068, NFL 0.998/1.018 and NHL 0.869/1.028. **Booster σ needs no widening after a move.** Re-reading the line is the whole adjustment.

### 3.5 X4/X6 — *PROT books in the Kalshi pool: width, floor and anchor loss [M, no outcomes]

Each leg's first and last listed quote, built from 92 pool builds. Trusted Odds API start only, pregame only, legs listed for ≥ 1 h.

| Class | Legs | Median lead at first / last quote | Mean \|Δmid\| | 90c+ that fell under 90 (listed) | 5c+ wide still 5c+ at last | Anchors (ask ≥ 96c) under 96 at last |
|---|---:|---|---:|---:|---:|---:|
| NBA *PROT | 497 | 10.1 h / 0.32 h | 1.17c | 8.9% (180) | **30.9% (262)** | 17.7% (62) |
| NFL *PROT | 166 | 11.8 h / 0.15 h | 1.03c | 22.2% (18) | **47.5% (120)** | 1 of 4 |
| NBA spread | 65 | 19.7 h / 2.3 h | 0.73c | 1.5% (65) | 36.8% (19) | — |
| NBA team total | 46 | 19.9 h / 0.57 h | 1.09c | 0% (45) | 11.8% (17) | — |
| NFL spread / team total | 22 / 26 | 14.5 h | 0.73c / 0.31c | 0% / 0% | — / 0 of 1 | — |
| NHL team total | 35 | 25.4 h / 7.3 h | 0.91c | 0% (15) | 9.1% (33) | — |
| NCAAF spread / team total | 5 / 3 | 26.9 h | 2.4c / 1.3c | 0% | — | — |

**By lead at first quote, including legs that left the pool (upper bound):**

| Class | ≤ 8 h: n, 90c+ fell-or-dropped, anchor lost-or-dropped | 8–12 h | > 12 h |
|---|---|---|---|
| NBA *PROT | 235; 11.3% (80); **17.9% (28)** | 128; 11.1% (45); 9.1% (11) | 226; 13.7% (73); **28.1% (32)** |
| NFL *PROT | 60; 12.5% (8); 2 of 3 | 100; 44.4% (9); — | 26; 0 of 3; 0 of 1 |

- **R3 fails for *PROT.** Standard books tighten by tip (3.6% stay wide; CLA-725). *PROT books mostly don't: 31% (NBA) and 48% (NFL) stay 5c+ wide. CLA-679 reported 9.5% at 1–3 h on Dec 27 [V], which suggests the share depends on the day, so the rule must not assume they tighten.
- **The NBA *PROT 90c floor-loss rate (8.9% listed, 11–14% upper bound) matches CLA-725's standard NBA/NHL rate (7.7% ≤ 8 h).** R1's swap workload transfers to *PROT.
- **Anchor loss is the binding *PROT cost.** One in four of the >12 h anchors is gone or under 96c by tip.
- Standard game-line legs left the pool far more often (NBA 51%, NFL 32%), and mostly for selection reasons. Their upper bounds aren't informative, so they aren't used for rules.

### 3.6 X5 — NFL drift timing [M]

See the table in §0.4. Mean absolute total move to close: 0.69 pts from T−48 h, 0.60 from T−12 h, 0.58 from T−8 h, 0.46 from T−3 h and 0.30 from T−1 h. Spread: 0.60, 0.48, 0.47, 0.34 and 0.21.

- **About half of the mean absolute total move measured from T−8 h is still to come at T−1 h** (0.30 of 0.58 pts).
- **NFL needs its re-read late, not its build late.** The NBA/NHL 8 h window rule (R4) carries over to NFL only as "re-read after inactives".
- NCAAF has no line path on disk (DK open/close only), so its timing is **[U]**. By default, use the NFL rule (Saturday news and weather).

---

## 4. Rule set `lsr754_v1` (shadow; layers on `lsr725_v1`)

### 4.1 Feature definitions

| Feature | Definition | Source |
|---|---|---|
| `total_build`, `total_now` | Consensus book total for the game at build, and at the ≤ 15 s re-read (DK or Odds API main line) | pool `sharp_p` context / Odds API; **Kalshi-implied total** if no book: the strike where the Kalshi O/U mid crosses 0.50 |
| `sigma_sport` | Close-residual SD: NBA 17.7, NCAAB 16.9, NCAAF 14.9, NFL 12.9, NHL 2.45 (this run, Oct–Dec); MLB **[U]**, use 4.4 runs [H] until measured | §3.3 |
| `cushion_now_sigma` | Over-NO booster: (strike − `total_now`) ÷ `sigma_sport`. Under-NO booster: (`total_now` − strike) ÷ `sigma_sport` | — |
| `total_move` | `total_now` − `total_build` | — |
| `toward_strike` | `total_move` moves toward the strike by ≥ 1.5 pts (NHL 0.5 goals; MLB 0.5 runs [H]) | §3.3 |
| `prot_wide_build` | *PROT YES leg with ask − bid ≥ 0.05 at build | §3.5 |
| `nfl_post_inactives` | `lead_now_min` ≤ 75 for NFL/NCAAF legs | §3.6 |
| `mid_now`, `p_use`, `hidden`, `κ` | As in CLA-725 §4.1 | [V] |

### 4.2 Rules

| ID | Rule | Kalshi | Dabble | Evidence | Class |
|---|---|---|---|---|---|
| **X1** | R1/R2 apply in **all six sports**: floor, κ and caps use `p_use` from `mid_now`; β = 0; no momentum or reversion term | yes | yes | §3.1–3.2: close calibrated in all 5 buckets pooled; WF β no better than close-only in any sport | integrity |
| **X2** | Booster re-read: recompute `cushion_now_sigma` from `total_now`. If `toward_strike`, re-price the leg at `mid_now`. If `p_use < floor` → **SWAP**, either to a farther strike on the same game (a safer rung, allowed if caps hold) or to another game's booster. Never keep a booster on its build-time cushion | yes | yes (book-line version, §4.5) | §3.3: open-anchored miss 11.8% vs 7.6% close-anchored for risers; z 4.3 vs flat | integrity |
| **X3** | No σ inflation and no move-size haircut on boosters after a move | yes | yes | §3.4: SD 1.003 vs 0.997 | integrity (removes a candidate rule) |
| **X4** | *PROT YES with `prot_wide_build` is not counted toward rung feasibility until a re-read shows width < 5c. For each such anchor, carry a **different player's** anchor on the bench. Never a tighter rung on the same player | yes | n/a | §3.5: 31% (NBA) and 48% (NFL) still 5c+ at last listed quote | operational |
| **X5** | NFL/NCAAF: final re-read at T−75 min or later (after inactives). Any NFL/NCAAF build made before T−90 min carries a bench ≥ 20% of legs | yes | yes (finalize after inactives) | §3.6: total moves ≥ 1 pt from T−8 h 31%, from T−3 h 24%, from T−1 h 14% | operational |
| **X6** | Anchor bench: builds more than 12 h out carry one spare anchor (different player, *PROT YES ≥ 96c, A1 hidden ≤ 0.025) per three anchors | yes | n/a | §3.5: NBA *PROT anchors lost or dropped 28.1% > 12 h vs 17.9% ≤ 8 h | operational |
| **X7** | NCAAB: unchanged (off Kalshi; R9). DK confirms the direction of the faller overstatement (−2.9 pp, SE 4.0) | BLOCK | default BLOCK | §3.1 | standing order |
| **X8** | MLB (when in season): X1–X3 apply. Re-read after the lineup and probable pitcher are confirmed. A probable-pitcher change after build = automatic re-read, and **SWAP** any K, outs or total leg tied to that pitcher | yes | yes | §5.6 plan; **[U]** | integrity |

### 4.3 Pseudocode

```
def reread(leg, now):
    leg.mid_now = (ask_now + bid_now) / 2
    leg.p_use = min(leg.mid_now, leg.model_p if leg.prob_source == "model" else 1.0)
    if leg.is_booster:
        tot = book_total_now(leg.game_key) or kalshi_implied_total(leg.game_key)
        leg.cushion_now_sigma = signed(leg.strike - tot) / SIGMA[leg.sport]
        if toward_strike(leg.total_build, tot, leg.side) and leg.p_use < FLOOR:
            return swap(leg, prefer=["farther_strike_same_game_if_caps_ok", "other_game_booster"])
    if leg.is_prot and leg.width_now >= 0.05:
        return "HOLD_NOT_COUNTED"                     # X4; bench has a different player's anchor
    if leg.sport in ("NFL", "NCAAF") and lead_min(leg, now) > 75:
        return "REREAD_AGAIN_AFTER_INACTIVES"        # X5
    if leg.p_use < FLOOR:
        return swap(leg, prefer=["different_player", "different_game"])  # R1/X1, never tighter rung
    return "KEEP"
```

### 4.4 Ticket-level effect (dollars)

- A ticket's true win probability is Π p_i. Swapping a booster whose true hit fell from 0.93 to 0.88 back to a 0.93 leg multiplies the ticket's win probability by 0.93 ÷ 0.88 = **1.057**.
- At a $5.00 stake on a 100x ticket with true win probability 0.70% (CLA-725 §4.4), that is about **+$0.20 of expected value per rescued booster** (5 × 100 × 0.0070 × 0.057).
- How often a rescue is needed depends on build lead. NFL paths (§3.6): from a T−8 h build, 31% of totals move ≥ 1 pt and 4.3% move ≥ 2 pts by close, about half of them toward any given strike side. That suggests about 2–15% of boosters per build need an X2 re-price [H on M]. The open→close panel (57% of games moved ≥ 1.5 pts) overstates it, because the open is far earlier than any build.
- It costs nothing except a re-read, and it never lowers a leg's true probability.

### 4.5 Dabble 16

1. Dabble's own line may stay put while the market moves. Compute X2's cushion against the **current sharp total**, not Dabble's posted line.
   - If the market moved **away** from Dabble's line (Dabble under 228.5, market now 222.5), the leg's true hit rose. Keep it and rank it higher.
   - If the market moved **toward** it, rank it lower or swap it.
2. Same for sides: use the current sharp moneyline or spread for p, never the Dabble price (CLA-552 [V]: Dabble no-vig isn't the minimum).
3. **Exactly 16 legs.** Finalize NHL slates after the ~2:30 PM PT goalie reports, and NFL slates after inactives (X5). Blaine places Dabble slips himself; this produces a list only.

---

## 5. Cross-sport transfer table

### 5.1 NBA
- **Analog:** Kalshi mid re-read (CLA-725), DK open→close, *PROT books.
- **Data:** tracker 5,497 legs [V]; DK 447 games; pool *PROT 589 legs.
- **Expected effect on leg hit probability:** fallers −4 pp vs build (CLA-725). Booster cushion error +5.8 pp miss for risers measured from the open (12.5 vs 6.7). *PROT width persists (31%).
- **Test plan:** forward shadow X2 on every NBA tail-total booster. Log `total_build`, `total_now`, strike and outcome. Promote X2's accuracy claim only if open-anchored misses exceed now-anchored misses at t ≥ 3 over 10+ slates.

### 5.2 NHL
- **Analog:** team-total and game-total NO boosters; goalie confirmation moves.
- **Data:** tracker 881 legs [V]; DK 317 games (only 25 moneyline legs ≥ 0.70); pool 53 legs.
- **Expected effect:** risers 5.6 → 11.1% (n 18, tiny); the 1σ under-tail 21.1 → 31.6% after falls. NHL moves are rarer (sd 0.42 goals) but large relative to σ.
- **Test plan:** split re-reads before and after the ~2:30 PM PT goalie report. Measure X2 on NO Over 9.5 / team-total legs with a goalie-change flag. Forward only.

### 5.3 NFL
- **Analog:** inactives and weather drift; *PROT books.
- **Data:** 802 graded games plus 823 paths (2024–26); pool *PROT 186 legs.
- **Expected effect:** booster miss 8.3 → 14.0% when anchored on the open after a rise. Drift is back-loaded (X5). *PROT width persists at 48%.
- **Test plan:**
  - Re-run §3.6 on the 2026 weeks with Kalshi quotes (`data/raw/weekend_football/<stamp>/`) once they're past the seal date. Measure Kalshi rung drift from T−3 h to T−1 h.
  - Shadow S754-1 (margin β +0.26) on 2027 data only.

### 5.4 NCAAB
- **Analog:** same as NBA; research only.
- **Data:** tracker 6,550 legs [V]; DK 2,065 games.
- **Expected effect:** fallers −2.9 pp vs close (DK) and −3.6 pp vs last mid (Kalshi, CLA-725). Booster rows match the other sports (7.2 → 10.2%).
- **Test plan:** none for live use (standing exclusion). Keep NCAAB as the largest calibration cross-check for X2.

### 5.5 NCAAF
- **Analog:** spread NO and team-total legs; opt-out news drift.
- **Data:** DK 260 games (no bowls in this table); pool 19 legs.
- **Expected effect:** the largest open-anchor penalty: 11.1 → 18.1% for risers.
- **Test plan:**
  - Bowls have the ESPN close-contamination issue [V CLA-062], so a bowl X2 test must use `research/ncaaf_specialist/stale_line_checks.md` daily DK lines instead of the ESPN close.
  - Timing is [U]; default to X5.

### 5.6 MLB
- **Analog:** lineup and probable-pitcher posting (T−4 h to T−1 h); weather and wind totals; K and outs floors.
- **Data:** none testable now. It's the off-season, and line history exists only in a SQLite DB this brief forbids. `research/mlb_specialist/backtests` has K/outs calibration but no line moves [V].
- **Expected effect:** by analogy, the same direction. A scratched starter moves K floors and totals by far more than 1.5σ-equivalents. X8 is an integrity rule.
- **Test plan** (when the season opens, or from an approved export of `odds_hist.db` by a worker allowed to read it):
  - Rebuild §3.1–3.4 with run lines and totals (σ measured, not the 4.4 placeholder).
  - Tag every game with a probable-pitcher change.
  - Score open- vs current-anchored K floors.

---

## 6. Worked examples (placement-time logic; no Dec 27+ outcomes)

The tickers, players and prices in examples 1–3 are **hypothetical** illustrations of the rules, not legs from today's pool.

1. **NBA booster, total rises after build.**
   - `KXNBATOTAL-…-T250` NO Over 250.5 is built when the book total is 224.5: cushion (250.5 − 224.5) ÷ 17.7 = 1.47σ.
   - At the re-read the total is 228.5: cushion 1.24σ. The toward-strike move is 4 pts (≥ 1.5).
   - Re-price at `mid_now`. If p_use < 0.90, **SWAP** to the 255.5 strike (cushion 1.53σ, if it isn't capped) or to another game's booster.
   - Evidence: pooled 1.5σ misses are 11.8% when anchored on a stale line, against 7.6% on the current line.
2. **NFL *PROT anchor built at 10 AM PT for a 1:25 PM PT kick (T−3.4 h).**
   - Lamb receptions 2+ *PROT is 0.98/0.92 (6c wide). Under X4 it isn't counted toward rung feasibility; a different player's anchor sits on the bench.
   - X5: final re-read at 12:10 PM PT or later, after inactives. If it's still 5c+, keep the bench anchor.
   - Never Lamb's 1+ rung.
3. **Dabble total, stale Dabble line.**
   - Dabble offers Under 47.5 (NFL). The market total moved from 46.5 to 44.0 after Dabble posted.
   - The current-line cushion is (47.5 − 44.0) ÷ 12.9 = 0.27σ, against 0.08σ at Dabble's posting time. The leg's true hit rose, so rank it up.
   - The opposite move (to 49.0) means rank it down or swap it. Exactly 16 legs either way.
4. **Moneyline YES leg.**
   - An NCAAF favourite opened at 0.78 and closed at 0.86. Use 0.86 (pooled up 2–5: close −0.5 pp vs open +2.9 pp).
   - Don't add a "steam" bonus: β = 0, and the big-riser close cell is +3.2 (SE 2.2).
5. **$ example:** see §4.4. About +$0.20 of expected value per rescued booster on a $5.00 100x ticket. Nothing here changes the stake. Stakes stay as Blaine requests.

---

## 7. Shadow-output schema `cla754.xsport_reread.v1`

One JSON line per leg per re-read, beside CLA-725's `cla725.leg_select.v1` row. It never gates until promoted.

```json
{
  "schema": "cla754.xsport_reread.v1", "mode": "shadow", "promotes": false,
  "as_of_utc": "2026-12-28T20:10:00Z", "venue": "kalshi", "sport": "NFL",
  "ticker": "KXNFLTOTAL-26DEC28XXXYYY-T52", "side": "no", "leg_type": "tail_total_no",
  "game_key": "26DEC28XXXYYY", "start_utc": "2026-12-28T21:25:00Z", "start_trusted": true,
  "lead_now_min": 75, "nfl_post_inactives": true,
  "strike": 52.5, "total_build": 45.5, "total_now": 47.0, "total_src": "odds_api_consensus",
  "sigma_sport": 12.9, "cushion_build_sigma": 0.543, "cushion_now_sigma": 0.426,
  "toward_strike": true, "total_move": 1.5,
  "mid_build": 0.93, "mid_now": 0.90, "p_use": 0.90,
  "is_prot": false, "prot_wide_build": null, "width_now_c": 2,
  "rules": {"X1": "PASS", "X2": "REPRICE_PASS", "X3": "n/a", "X4": "n/a", "X5": "PASS", "X6": "n/a", "X8": "n/a"},
  "verdict": "KEEP", "swap_to": null,
  "postmortem_tags": ["BOOSTER_TOTAL_MOVED_TOWARD"]
}
```

New post-mortem tags: `BOOSTER_TOTAL_MOVED_TOWARD`, `BOOSTER_TOTAL_MOVED_AWAY`, `PROT_WIDE_AT_TIP`, `ANCHOR_LOST_BEFORE_TIP`, `NFL_PRE_INACTIVES_FINAL`, `MLB_PITCHER_CHANGE`.

---

## 8. Impact on each priority

| Area | Finding | Rule |
|---|---|---|
| Protected star floors | *PROT width persists (31–48%); anchors are lost 9–28% by tip | X4, X6; switch player, never rung |
| Right-tail breakouts | Not tested: no breakout ladders with open/close on disk | log only |
| Tail-total / spread boosters | Current-total cushion; open-anchored risers miss 11.8% vs 7.6% | **X2**, X3 |
| Dabble 16 | Use the current sharp line for cushion and p, not Dabble's posted line | §4.5; exactly 16 |
| Multiplier efficiency | Swaps cost nothing in multiplier at equal κ; X4 stops infeasible rungs from being counted | X4 |
| Pre-bet / post-mortem | Six new tags (§7) | shadow log |

---

## 9. Promotion criteria

1. Blaine sees it and says yes. No live code changes before that.
2. **X1–X3 (integrity)** need Blaine's yes and a shadow log showing that the re-read has a `total_now` for every booster. No t-stat is required: they use the calibrated number, and X3 removes a rule. X2's *accuracy* claim (open-anchored excess miss) is promoted from integrity to alpha only at forward t ≥ 3 on Kalshi legs over 10+ core slates.
3. **X4–X6 (operational)** promote once the shadow log reproduces §3.5/§3.6 rates within ±10 pp over 10+ slates (NFL: 4+ Sundays).
4. **X8** needs an MLB rebuild of §3.1–3.4 at season start.
5. No rule may force a tighter rung, drop *PROT, turn off Protected Picks, admit NCAAB to Kalshi, or change Dabble's 16-leg count. Dec 27+ results stay sealed. One untouched holdout is kept.

---

## 10. Multiple-testing ledger (this brief)

All entries are in `CLA-754_scripts/multiple_testing_ledger.jsonl`.

| Family | Cells | Best \|z\| | Status |
|---|---:|---:|---|
| F1 moneyline move bucket × sport, vs close | 24 + 10 pooled | 1.9 (NCAAB flat +1.9, SE 1.0) | calibrated; integrity X1 |
| F2 moneyline β walk-forward | 5 | 1.3 (NFL) | null |
| F3 total/margin β OLS | 9 (+ pooled) | **2.6** (NFL margin) | below Bonferroni 2.9; shadow S754-1 |
| F4 tail anchor (pre-registered: 1.5σ over, risers, open vs close) | 5 sports + 2 halves | pooled 4.3 (open-anchored vs flat) | partly mechanical; X2 integrity |
| F5 floor 0.80 class × sport | 12 | 1.6 (NFL rose) | direction only |
| F6 moved vs flat volatility | 2 | 0.5 | null → X3 |
| F7 pool drift classes × lead | 13 + 18 | descriptive | operational X4–X6 |
| F8 NFL path lead | 6 | descriptive | operational X5 |

---

## 11. Not verified

- *PROT book width and anchor loss on more than 36 hours of pool builds (Dec 26 evening to Dec 28 morning). CLA-679 saw 9.5% still wide at 1–3 h on Dec 27 [V]. The day-to-day spread is unknown.
- The Kalshi-implied total fallback for X2 when no book total is in the pool. Not built or tested.
- NCAAF drift timing, MLB everything.
- Whether pool drop-outs are price-driven. The upper bounds in §3.5 include selection churn.
- Whether the placer's re-read can fetch `total_now` at all. CLA-643 [V] says the pool carries no book stamp.

## 12. Files

All in `research/claude_architect/reports/CLA-754_scripts/`:

- `gl754.jsonl`: 3,891-game 5-sport open/close table with scores, all Pacific dates ≤ Dec 26.
- `gl_grading.jsonl`, `gl_nbasum.jsonl`, `gl_cfb.jsonl`: per-source extracts.
- `poolsnap754.jsonl`: 25,530 leg rows from 92 pool builds (prices and starts only).
- `README.md`: every jq program used, with check values.
- `lsr754_reread.py`: the prototype (unexecuted).
- `multiple_testing_ledger.jsonl`.
