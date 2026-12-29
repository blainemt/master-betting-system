# CLA-073 — All-Sport Independent Tail-Total & Alt-Spread Booster Engine with Sport-Specific Blowup Vetoes

**Author:** Claude Architect (Worker 5) · **Date:** 2026-12-26 (PT) · **Status:** research / spec only. No production code, database, RFQ, order or git action was taken.

**Evidence tags.** [M] measured in this run from local files · [R] taken from a repo document · [U] unverified prior (no local data; do not trade on it).

**Runner note.** Python and DuckDB were refused in this runner, so every number below comes from single-line `jq` programs over JSON/CSV files. The Odds API parquet (alt-line prices) was therefore not read. Extracts are saved in `research/claude_architect/reports/CLA-073_scripts/` (Appendix A).

---

## 1. Executive summary

1. **Tail rungs have stable, well-calibrated hit rates when they are defined relative to the closing line.** Probabilities fitted on an earlier period and scored on a later one landed within about 1 point at 90%+ and 95%+ in every sport tested [M]:

   | Sport (train → test) | Test games | 90–95% bin: predicted → realized | 95–98% bin: predicted → realized |
   |---|---|---|---|
   | NFL (1999–2019 → 2020–2026) | 1,921 | 92.67 → 93.63 (+0.96 ± 0.24) | 96.69 → 97.18 (+0.49 ± 0.17) |
   | MLB (2021–2023 → 2024–2025) | 4,000 | 92.80 → 93.08 (+0.28 ± 0.22) | 96.75 → 97.08 (+0.33 ± 0.15) |
   | NBA (first 172 → last 172 games of 2026-27) | 172 | 92.66 → 93.53 (+0.87 ± 0.69) | 96.76 → 98.05 (+1.29 ± 0.34) |
   | NCAAF (first 155 → last 156 games of 2026) | 156 | 92.90 → 94.33 (+1.42 ± 0.90) | 96.39 → 97.85 (+1.46 ± 0.56) |
   | NHL (2024-26 reconstructed → 2026-27 exact) | 600 | NO Over 9.5: 93.26 → 92.33 (−0.93 ± 1.02) | NO Over 10.5: 95.80 → 94.17 (−1.63 ± 0.82); YES Over 2.5: 96.58 → 97.00 (+0.42 ± 0.74) |

   Errors are game-clustered standard errors in percentage points. NHL is the one sport where the tail moved against the NO side: scoring has risen three seasons running.

2. **The busts are independent across games.** The variance of bust counts per slate matches a binomial: dispersion 0.91–1.01 for NFL weeks, 1.05–1.10 for MLB dates, 0.92–1.04 for NHL dates [M] (§6). "Independent booster" is a fair description for legs from different games.

3. **These legs are not cheap. On Dec 26 the pre-game Kalshi asks sat 0.4 to 3.3 cents above the line-matched historical hit rate on nine of ten legs checked** (§7) [M]. Treat a booster as a payout lever with a known bust cost, not as edge. The one leg at or below its historical rate was NHL NO Over 9.5 at 92¢ (92.3% this season), which is also the least safe.

4. **Several Dec 26 "98¢" examples in the GB-145 universe file were in-play prices.** TOR@ORL tipped at 4:00 PM PT with a DraftKings total of 216.5; a pre-game NO Over 235.5 hits about 86% of the time, so 98–99¢ at the 5:00 PM snapshot was a live price. PIT@CAR, NYI@BOS and TB@FLA were also under way. The universe counts mix pre-game and live markets and overstate the pre-game supply of 95%+ legs (§7.2).

5. **Vetoes that the local data support** [M]:
   - **NFL wind ≥ 15 mph:** YES Over floors hit 5 points less often at 14 points under the total (81.4% vs 86.5% in 1999–2019; 83.5% vs 88.4% in 2020–2026). NO Over ceilings hit more often. The sign holds in both periods.
   - **NHL goalie quality (pre-game, both starters):** Over 9.5 landed 8.1% of the time in the worst tercile vs 5.0% in the best (z ≈ 2.9, three seasons). Combined with a high-scoring recent environment the rate is 8.9% vs 4.4%.
   - **NHL empty-net goals:** 25% of two-goal-or-more wins and 39% of three-goal-or-more wins were created by an empty-net goal. Puck-line NO at 1.5 and 2.5 is not a booster.
   - **MLB park:** fixed-run offsets fail at Coors on the low side (YES Over total−6: 86.5% vs 95.3% elsewhere). Rungs must scale with the total.
   - **Line-relative, never absolute:** NFL "NO favourite by 14.5+" hits 85% for small favourites and 56% for favourites of 10.5 or more.

6. **Vetoes the local data do not support** [M]: NHL referee crew penalty index (wrong sign, z ≈ 1.1, 419 games), NHL back-to-back (6.6% vs 6.7%), NHL "backup goalie" as a label (only the quality number matters), NBA pace gap conditional on the DraftKings total (no monotone pattern, 220 games), NFL dome (same as low wind). These stay as shadow features only.

   **The existing BP-88 builder (`research/live_snipe/tail_total_boosters.py`, commit e5fe9f6c9) was audited against these tables (§8.6).** Its NBA rule (line ≥ 255.5 and 25 points over the consensus total) hits 95.6% and is sound. Its NFL margin floor of 12 points admits legs that hit only 81–85%; 90% needs 18–19 points and 95% needs 24. Its NHL "consensus total ≤ 6.0" test, dual-backup veto, high-penalty-crew veto and NBA close-spread overtime veto are not supported by the local data.

7. **Floors beat ceilings in right-skewed sports.** At the same distance from the line, the under-side floor is safer than the over-side ceiling: NFL 21 points gives 96.5% for YES Over vs 93.1% for NO Over; MLB 6 runs gives 95.3% vs 90.0% [M]. NBA is symmetric.

8. **No local soccer history exists**, and web access is withheld in this runner. Soccer rungs are specified from Poisson priors [U] and a build job is queued (§11, TT-09). Under those priors a 97¢ NO Over 5.5 or a 96–98¢ YES Over 0.5 is only fair in unusually low- or high-total fixtures.

9. **Deliverables:** rung tables by sport (§4), calibration (§5), veto register with status (§8), an audit of the existing builder's thresholds (§8.6), engine design (§9), ranked candidate schema with a worked Dec 26 example (§10), and 14 Freebuff backtest jobs (§11).

---

## 2. Scope and standing rules

### 2.1 Combo eligibility on Dec 26 2026 [R: `research/discovery/all_sport_booster_universe.md`]

| Status | Sports |
|---|---|
| Eligible, both sides, in scope here | NHL, NBA (spreads, totals, team totals, 1H/1Q spreads and totals), NFL, NCAAF, soccer (EPL, La Liga, Serie A, Ligue 1, EFL Championship, Scottish Prem, Belgian, A-League, Indonesian Liga) |
| Eligible but YES-only moneylines, so no tail-total or alt-spread booster | darts, cricket, international basketball; also `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q` (the NO side cannot be a leg) |
| **Not combo-eligible right now** | **Tennis** (ATP/WTA absent; only 2 ITF men's events listed), **UFC/MMA, golf, esports**, boxing, MLS, UCL/UEL. Their series exist but no event is in a combo collection. Recheck weekly. |
| Eligible but excluded by rule | NCAAB/WCBB. Never recommended for Kalshi parlays. |
| Off-season | MLB. Designed here for 2027. |

### 2.2 Rules carried into every output of this engine

- Protected Picks stays on for every Kalshi parlay. `*PROT` is mandatory on every YES player prop. This engine emits game-level legs only (totals, spreads, team totals, margins), for which no `*PROT` series exists; they ride inside a protected ticket and never replace a `*PROT` prop.
- Dabble slips stay at exactly 16 legs. A booster used on Dabble replaces a weaker leg; it never becomes a 17th.
- NCAAB/CBB is excluded from Kalshi parlay recommendations.
- If a safer ceiling rung is capped (not listed, no size, 99–100¢, or the best maker stops quoting), **switch to another player or game. Never tighten the rung.**
- True leg hit probability ranks ahead of quote EV.
- Stakes are stated in dollars.
- This report places nothing. Any live use needs the owner's decision.

---

## 3. Data and method

### 3.1 Sources read

| Sport | File | Coverage | Line source |
|---|---|---|---|
| NFL | `data/raw/nfl_games.csv` | 7,504 games with a spread and total, 1999–2026, incl. roof, temperature, wind, overtime | nflverse closing spread and total |
| NCAAF | `reports/CLA-062_scripts/gx.jsonl` | 311 completed 2026 games | ESPN/DraftKings close (uncertified capture time) |
| NBA | `data/raw/nba_v2/summary/*.json` | 344 games, Oct 20–Dec 25 2026, with quarter scores | DraftKings line in ESPN `pickcenter` (uncertified capture time) |
| NHL | `reports/CLA-068_scripts/games.jsonl`, `reports/CLA-060_scripts/goalie_games.jsonl`, `gctx.jsonl`, `refs.jsonl`, `data/raw/nhl_v2/espn/*.json` | 600 games of 2026-27 with exact scores; 3,224 games over three seasons from goalie logs; 139 games with an ESPN total | None for the three-season set |
| MLB | `reports/CLA-046_scripts/sbr_clean.jsonl` | 10,453 games, 2021–Aug 2025, in-game "closes" already filtered out | SBR retail consensus close |
| Soccer | none on disk | — | — |
| Kalshi | `research/discovery/all_sport_booster_universe.md`, `gb145_rfq_experiments/*.json` | Dec 26 snapshot and RFQ tests | — |

### 3.2 Rung definition

Every rung is a half-point Kalshi-style line set at an integer offset `k` from the closing anchor:

- **NO Over ceiling:** rung = floor(total + k) + 0.5. Hits when the final total ≤ floor(total + k).
- **YES Over floor:** rung = floor(total − k) + 0.5. Hits when the final total ≥ floor(total − k) + 1.
- **NO favourite wins by more than spread + k:** hits when the favourite's margin ≤ floor(|spread| + k).
- **NO underdog wins by X.5+:** absolute rung; hits when the underdog's margin ≤ X.
- **Team totals:** anchor is the implied team total, (total ± |spread|) / 2.
- **NBA 1H and 1Q:** no period lines are on disk, so the anchors are proxies: total/2 and total/4, spread/2 and spread/4. Treat these as approximate.
- **NHL:** rungs are absolute (2.5, 9.5, 10.5 …) because no closing total history is readable here.

### 3.3 Splits and calibration

- Chronological splits only: NFL 1999–2019 vs 2020–2026; MLB 2021–2023 vs 2024–2025; NBA and NCAAF first half vs second half of the season by date; NHL prior two seasons vs 2026-27.
- Calibration: for every family and every integer offset, the training hit rate is the predicted probability. Each test leg is scored against it. Legs are pooled into 90–95%, 95–98% and 98%+ bins. Rungs from one game are nested, so standard errors are clustered by game.
- Wilson 95% lower bounds are reported for the rungs the engine would use (§4.7).

### 3.4 NHL reconstruction

Goalie logs give goals against per goalie, which exclude empty-net and shootout goals. For 2026-27 the exact score is known, so: total = goalie goals against + 1 if a shootout + empty-net goals. Empty-net goals were recovered as the remainder (0 in 393 games, 1 in 187, 2 in 18; two games reconcile to −1 and are unexplained). For 2024-25 and 2025-26 the empty-net step is applied as a probability taken from 2026-27 (for example, 15.1% of games with nine other goals add an empty-netter). Three-season NHL figures are therefore **reconstructed**, and veto tests on them use the same weights.

---

## 4. Tail-rung hit rates by sport [M]

All figures are hit rates in percent for the stated leg.

### 4.1 NFL (line-relative; train 1999–2019 n = 5,583; test 2020–2026 n = 1,921)

| Leg | Offset k | Train | Test |
|---|---|---|---|
| NO Over (total + k) | 14 / 17 / 21 / 24 | 84.56 / 88.63 / 92.85 / 95.00 | 84.85 / 89.33 / 93.08 / 95.11 |
| YES Over (total − k) | 14 / 17 / 21 | 86.12 / 91.17 / 95.50 | 88.08 / 92.71 / 96.46 |
| NO favourite by more than (spread + k) | 14 / 17 / 21 / 24 | 85.01 / 89.13 / 93.91 / 95.90 | 86.99 / 91.15 / 95.00 / 97.19 |
| NO underdog wins by more than k (any spread) | 7 / 10 / 14 / 17 | 85.74 / 89.34 / 93.16 / 95.45 | 86.41 / 90.47 / 93.18 / 95.16 |
| NO favourite team total over (implied + k) | 14 / 17 / 21 | 91.01 / 94.75 / 97.62 | 93.18 / 96.72 / 98.54 |
| NO underdog team total over (implied + k) | 14 / 17 / 21 | 92.15 / 95.79 / 98.24 | 93.23 / 96.30 / 98.80 |
| YES favourite team total over (implied − k) | 10 / 14 / 17 | 85.26 / 93.39 / — | 87.98 / 94.48 / 97.35 |
| YES underdog team total over (implied − k) | 10 / 14 | 86.55 / 94.45 | 86.57 / 94.79 |

- The total residual has a standard deviation of 13.2–13.8 points in every total band, and the margin residual 12.9–13.3 in every spread band. Fixed-point offsets are sound for the NFL.
- A Normal curve with that deviation says 94.3% at 21 points. The measured ceiling is 93.1% and the measured floor 96.5%. Use the empirical table, not a Normal.
- Win-margin legs (`KXNFLWINMARGIN`, "NO team by 15+") are the same event as the spread NO at 14.5.

**Absolute rungs mislead.** By closing spread band, all seasons:

| Favourite's spread | Games | NO favourite by 14.5+ | NO favourite by 21.5+ | NO underdog by 7.5+ | NO underdog by 10.5+ | NO underdog by 14.5+ |
|---|---|---|---|---|---|---|
| 0–3 | 2,718 | 84.77 | 92.49 | 79.25 | 84.73 | 89.37 |
| 3.5–7 | 3,031 | 76.44 | 88.35 | 87.69 | 90.83 | 94.39 |
| 7.5–10 | 1,049 | 67.78 | 82.08 | 92.09 | 94.09 | 96.19 |
| 10.5+ | 706 | 56.23 | 74.08 | 94.76 | 96.74 | 98.02 |

Not measured: NFL 1H/1Q tails (no quarter scores readable here).

### 4.2 NCAAF (2026 season, n = 311; halves split at Nov 21)

| Leg | Offset k | All | First half | Second half |
|---|---|---|---|---|
| NO Over (total + k) | 17 / 21 / 24 / 28 | 85.21 / 89.71 / 94.86 / 96.46 | 83.87 / 89.03 / 94.19 / 96.13 | 86.54 / 90.38 / 95.51 / 96.79 |
| YES Over (total − k) | 14 / 17 / 21 | 81.99 / 88.42 / 93.89 | 79.35 / 86.45 / 92.26 | 84.62 / 90.38 / 95.51 |
| NO favourite by more than (spread + k) | 17 / 21 / 24 / 28 | 88.42 / 91.00 / 92.60 / 94.53 | 87.74 / 91.61 / 92.26 / 94.19 | 89.10 / 90.38 / 92.95 / 94.87 |
| NO underdog wins by more than k | 7 / 10 / 14 / 17 | 86.50 / 88.10 / 91.32 / 93.57 | 81.94 / 85.16 / 89.03 / 91.61 | 91.03 / 91.03 / 93.59 / 95.51 |

- Residual deviations are 14.6 (total) and 15.7 (margin), against 13.3 in the NFL. College rungs need offsets about 15–20% wider for the same probability.
- With a favourite of more than 14 points (n = 64), NO underdog by 7.5+ hit 96.9% and by 14.5+ 98.4%.
- One season only. Bowl opt-outs (CLA-062) are a separate anchor-validity problem.

### 4.3 NBA (2026-27 to Dec 25, n = 344)

Residual deviations: game total 17.4, margin 14.2, first-half total 11.1, first-quarter total 8.0, first-half margin 11.1, first-quarter margin 8.8.

| Leg | Offset k | Hit % |
|---|---|---|
| NO Over (total + k) | 20 / 22 / 25 / 27 / 30 / 35 | 88.37 / 90.70 / 93.31 / 94.77 / 95.93 / 97.38 |
| YES Over (total − k) | 20 / 22 / 25 / 28 / 30 / 35 | 89.53 / 90.41 / 92.73 / 95.35 / 96.22 / 97.97 |
| NO favourite by more than (spread + k) | 15 / 20 / 22 / 25 / 28 / 30 | 85.47 / 91.57 / 93.02 / 95.35 / 97.09 / 97.67 |
| NO underdog wins by more than k | 10 / 15 / 20 / 25 | 87.79 / 92.15 / 96.51 / 99.13 |
| NO team total over (implied + k), 688 team-games | 13 / 16 / 20 / 24 | 88.52 / 92.88 / 96.51 / 98.55 |
| YES team total over (implied − k) | 13 / 16 / 20 / 24 | 87.79 / 92.01 / 95.49 / 98.11 |
| NO 1H Over (total/2 + k) | 12 / 15 / 18 / 21 | 85.47 / 92.73 / 95.93 / 97.09 |
| YES 1H Over (total/2 − k) | 12 / 15 / 18 | 85.17 / 90.12 / 94.48 |
| NO favourite 1H by more than (spread/2 + k) | 12 / 15 / 18 | 85.47 / 91.28 / 94.48 |
| NO 1Q Over (total/4 + k) | 9 / 11 / 13 | 86.63 / 93.02 / 95.64 |
| NO favourite 1Q by more than (spread/4 + k) | 9 / 11 / 13 | 85.17 / 91.28 / 93.31 |

- Split halves agree at the far rungs: NO Over +25 was 93.0% then 93.6%; NO favourite +25 was 94.8% then 95.9%.
- Early-season variance was higher (total deviation 18.2 before Nov 12, 16.5 after).
- Absolute spread rungs mislead here too: with a favourite of 9 or more (n = 79), NO favourite by 24.5+ hit 83.5% and by 30.5+ 87.3%.
- A full-game total ceiling and a spread ceiling on the same game did not bust together more than chance (2 joint busts vs 5.8 expected), but same-game legs are haircut by makers anyway [R].

### 4.4 NHL (absolute rungs)

**2026-27 exact, n = 600 (through Dec 22).** Mean total 6.35. Totals are odd 69.3% of the time because overtime adds exactly one goal (136 games went past regulation, 41 to a shootout).

| Leg | Hit % (hits / 600) | First 300 / last 300 |
|---|---|---|
| YES Over 2.5 | 97.00 (582) | 98.00 / 96.00 |
| YES Over 3.5 | 88.67 (532) | 90.33 / 87.00 |
| NO Over 8.5 | 81.67 (490) | 81.33 / 82.00 |
| NO Over 9.5 | 92.33 (554) | 94.00 / 90.67 |
| NO Over 10.5 | 94.17 (565) | 95.67 / 92.67 |
| NO Over 11.5 | 98.17 (589) | 99.00 / 97.33 |

Final-total counts: 1 goal 10, 2: 8, 3: 50, 4: 44, 5: 134, 6: 64, 7: 130, 8: 50, 9: 64, 10: 11, 11: 24, 12: 5, 13+: 6.

- **The 9.5 → 10.5 step buys only 1.8 points** (11 ten-goal games). **The 10.5 → 11.5 step buys 4.0 points** (24 eleven-goal games). Never pay more than 2¢ extra for 10.5 over 9.5; 11.5 is the real safety rung.
- A Poisson with the same mean puts 11.0% above 9.5. The actual share is 7.7%. A naive Poisson model under-rates the NO side.

**Team totals (1,200 team-games):** NO over 4.5: 77.33; NO over 5.5: 90.17; NO over 6.5: 96.42; YES over 0.5: 95.75; YES over 1.5: 82.33.

**Puck line, per team, without conditioning on the favourite:** NO home wins by 1.5+: 70.50; NO away wins by 1.5+: 71.83; by 2.5+: 79.33 / 81.00; by 3.5+: 91.17 / 92.00; by 4.5+: about 96.9 (5-goal margins occurred in 6.17% of games in total).

**Three seasons, reconstructed (§3.4):**

| Season | Games | NO Over 8.5 | NO Over 9.5 | NO Over 10.5 | YES Over 2.5 | Non-empty-net goals per game |
|---|---|---|---|---|---|---|
| 2024-25 | 1,312 | 83.84 | 93.49 | 96.10 | 96.64 | 5.67 |
| 2025-26 | 1,312 | 82.91 | 93.04 | 95.50 | 96.51 | 5.86 |
| 2026-27 (exact) | 600 | 81.67 | 92.33 | 94.17 | 97.00 | 5.98 |

Scoring is drifting up. Price NHL ceilings from the current season, not a multi-season pool.

**Conditional on the ESPN/DraftKings total (Nov 26–Dec 22, 139 games):** total 6.5 (n = 101): NO Over 9.5 91.09, NO Over 10.5 92.08, YES Over 2.5 97.03. Total 5.5 (n = 38): NO Over 9.5 86.84, YES Over 2.5 92.11. The 5.5 row is 38 games and is noise; the Odds API parquet is needed for a real line-conditional table (TT-02).

### 4.5 MLB (for 2027; 2021–Aug 2025, n = 10,453)

| Leg | Rung | 2021–22 (4,088) | 2023 (2,365) | 2024–25 (4,000) |
|---|---|---|---|---|
| NO Over (total + k) | 6 / 7 / 8 | 90.19 / 92.73 / 94.77 | 89.18 / 92.52 / 94.55 | 89.98 / 92.48 / 94.70 |
| YES Over (total − k) | 5 / 6 | 90.36 / 95.57 | 88.79 / 93.66 | 90.28 / 95.30 |
| NO Over, absolute | 14.5 / 15.5 / 16.5 | 88.94 / 92.44 / 94.08 | 87.06 / 90.49 / 92.85 | 89.50 / 92.13 / 94.25 |
| YES Over, absolute | 1.5 / 2.5 / 3.5 | 98.26 / 96.21 / 89.77 | 98.01 / 95.56 / 90.36 | 97.95 / 95.95 / 89.85 |
| NO favourite wins by X+ | 4.5 / 5.5 / 6.5 | 82.34 / 86.67 / 90.73 | 83.17 / 88.12 / 91.21 | 82.73 / 88.08 / 92.05 |
| NO underdog wins by X+ | 2.5 / 3.5 / 4.5 | 80.14 / 85.67 / 90.39 | 78.60 / 84.86 / 89.56 | 78.25 / 83.98 / 89.28 |
| NO team total over | 8.5 / 9.5 / 10.5 | 89.75 / 93.00 / 95.30 | — | 89.40 / 93.16 / 95.66 |
| YES team total over | 0.5 / 1.5 | 93.48 / 82.51 | — | 93.20 / 81.98 |

**Variance rises with the total, so fixed-run offsets drift:**

| Closing total | Games | Residual SD | NO Over total+6 | NO Over total+8 | YES Over total−6 | NO Over 2 × total |
|---|---|---|---|---|---|---|
| ≤ 7 | 818 | 3.94 | 91.56 | 95.72 | 97.43 | 93.40 |
| 7.5–8 | 3,519 | 4.22 | 90.54 | 95.14 | 96.65 | 95.14 |
| 8.5–9 | 4,363 | 4.44 | 89.89 | 94.93 | 94.11 | 96.33 |
| ≥ 9.5 | 1,753 | 4.79 | 87.74 | 92.70 | 92.98 | 96.75 |

The MLB engine should key rungs to the total band (or a ratio), not a single offset. Run-line rungs past 6.5 were inside the calibration pass (§5) but are not tabulated.

### 4.6 Soccer

No match history, closing lines or xG are on disk, and web access is withheld. Nothing was backtested. Independent-Poisson priors [U], shown only to frame the Kalshi asks:

| Leg | Expected goals 2.2 | 2.5 | 2.8 | 3.0 | 3.5 |
|---|---|---|---|---|---|
| NO Over 5.5 | 97.5 | 95.8 | 93.5 | 91.6 | 85.8 |
| YES Over 0.5 | 88.9 | 91.8 | 93.9 | 95.0 | 97.0 |

- A 97¢ NO Over 5.5 is fair only when the match total implies about 2.3 goals or fewer. A 96–98¢ YES Over 0.5 needs about 3.2–3.9. Real football has more 0–0 draws than independent Poisson, which makes the YES Over 0.5 case worse.
- First-half NO Over 3.5 at about 1.25 expected first-half goals: 96.2% under the same prior.
- These are not hit rates. TT-09 builds the real table.

### 4.7 Wilson 95% lower bounds for the rungs the engine would use [M]

| Rung | Hit % | Lower bound | Rung | Hit % | Lower bound |
|---|---|---|---|---|---|
| NFL NO Over +24 (test) | 95.11 | 94.05 | NBA NO Over +30 | 95.93 | 93.29 |
| NFL YES Over −21 (test) | 96.46 | 95.54 | NBA NO Over +35 | 97.38 | 95.10 |
| NFL NO favourite +24 (test) | 97.19 | 96.35 | NBA YES Over −35 | 97.97 | 95.86 |
| NFL NO fav team total +21 (test) | 98.54 | 97.90 | NBA NO favourite +30 | 97.67 | 95.48 |
| NFL NO dog team total +17 (test) | 96.30 | 95.36 | NBA NO underdog by 25.5+ | 99.13 | 97.47 |
| NFL YES fav team total −14 (test) | 94.48 | 93.37 | NBA NO team total +24 | 98.55 | 97.35 |
| NFL NO underdog by 17.5+ (test) | 95.16 | 94.11 | NBA NO 1H Over +21 | 97.09 | 94.73 |
| NHL YES Over 2.5 | 97.00 | 95.31 | MLB YES Over 1.5 (2024–25) | 97.95 | 97.46 |
| NHL NO Over 9.5 | 92.33 | 89.92 | MLB YES Over 2.5 (2024–25) | 95.95 | 95.29 |
| NHL NO Over 10.5 | 94.17 | 92.00 | MLB YES Over total−6 | 95.30 | 94.60 |
| NHL NO Over 11.5 | 98.17 | 96.75 | MLB NO Over total+8 | 94.70 | 93.96 |
| NHL NO team total 6.5 | 96.42 | 95.21 | NCAAF NO Over +28 | 96.46 | 93.78 |
| NHL YES team total 0.5 | 95.75 | 94.46 | NCAAF YES Over −21 | 93.89 | 90.66 |

With one season of NBA, NCAAF and NHL, a rung needs a point estimate near 97–98% before its lower bound clears 95%.

---

## 5. Calibration at 90%+ and 95%+ [M]

Predicted = training-period hit rate of the same family and offset. Realized = test-period hit rate. Differences in percentage points with game-clustered standard errors.

| Sport | Family | 90–95%: predicted → realized (diff ± SE) | 95–98%: predicted → realized (diff ± SE) | 98%+ |
|---|---|---|---|---|
| NFL | All eight families | 92.67 → 93.63 (+0.96 ± 0.24) | 96.69 → 97.18 (+0.49 ± 0.17) | 99.54 → 99.63 |
| NFL | Totals | 92.82 → 93.52 (+0.69 ± 0.37) | 96.60 → 96.82 (+0.22 ± 0.27) | 99.25 → 99.33 |
| NFL | Spreads | 92.42 → 93.19 (+0.77 ± 0.37) | 96.77 → 97.16 (+0.40 ± 0.24) | 99.36 → 99.53 |
| NFL | Team totals | 92.76 → 94.02 (+1.26 ± 0.25) | 96.69 → 97.51 (+0.82 ± 0.17) | 99.70 → 99.75 |
| MLB | All | 92.80 → 93.08 (+0.28 ± 0.22) | 96.75 → 97.08 (+0.33 ± 0.15) | 99.64 → 99.69 |
| MLB | Totals, line-relative | 94.07 → 94.16 (+0.09 ± 0.26) | 97.29 → 97.57 (+0.28 ± 0.18) | 99.78 → 99.79 |
| MLB | Totals, absolute | 92.68 → 93.19 (+0.51 ± 0.38) | 96.64 → 97.02 (+0.37 ± 0.25) | 99.08 → 99.19 |
| MLB | Run line | 92.02 → 92.19 (+0.17 ± 0.27) | 96.64 → 96.69 (+0.05 ± 0.19) | 99.61 → 99.67 |
| MLB | Team totals | 92.60 → 93.16 (+0.56 ± 0.28) | 96.55 → 97.10 (+0.56 ± 0.17) | 99.57 → 99.63 |
| NBA | All thirteen families | 92.66 → 93.53 (+0.87 ± 0.69) | 96.76 → 98.05 (+1.29 ± 0.34) | 99.63 → 99.66 |
| NBA | Full-game totals | 92.98 → 94.34 (+1.36 ± 1.16) | 96.88 → 98.68 (+1.81 ± 0.50) | 99.08 → 99.47 |
| NBA | Full-game spreads | 92.82 → 92.72 (−0.10 ± 1.20) | 97.03 → 97.50 (+0.47 ± 0.82) | 99.53 → 99.61 |
| NBA | Team totals | 92.31 → 93.34 (+1.03 ± 0.82) | 96.63 → 98.20 (+1.57 ± 0.41) | 99.72 → 99.68 |
| NBA | 1H and 1Q (proxy anchors) | 92.67 → 93.86 (+1.20 ± 0.92) | 96.66 → 97.65 (+0.99 ± 0.50) | 99.68 → 99.69 |
| NCAAF | All four families | 92.90 → 94.33 (+1.42 ± 0.90) | 96.39 → 97.85 (+1.46 ± 0.56) | 99.54 → 99.89 |
| NHL | NO Over 9.5 / NO Over 10.5 / YES Over 2.5 | 93.26 → 92.33 (−0.93 ± 1.02) | 95.80 → 94.17 (−1.63 ± 0.82); 96.58 → 97.00 (+0.42 ± 0.74) | — |

Reading:

- NFL and MLB tables are conservative by 0.3–1.0 points. Modern NFL tails are slightly thinner than the 1999–2019 table, most of all for team totals.
- NBA and NCAAF realized rates beat the prediction because variance fell in the second half of each season. A table built in October–November is safe to use later; a table built late is too generous for the next early season.
- NHL is the only sport where the ceilings under-delivered. Use the current-season table and a lower bound.
- This is calibration of the **empirical table**, not of Kalshi prices. Kalshi-quote calibration needs the quote log (TT-01).

---

## 6. Are the legs independent? [M]

Dispersion = observed variance of bust counts per slate ÷ binomial variance. A value of 1.0 is independence.

| Sport | Bust event | Slates | Bust rate | Dispersion | Slates with 2+ busts: observed vs independent |
|---|---|---|---|---|---|
| NFL (week) | NO Over +21 | 588 | 7.09% | 0.914 | 134 vs 140.1 |
| NFL (week) | YES Over −21 | 588 | 4.25% | 0.936 | 59 vs 64.0 |
| NFL (week) | NO favourite +21 | 588 | 5.81% | 1.000 | 106 vs 104.7 |
| NFL (week) | NO underdog by 14.5+ | 588 | 6.84% | 1.006 | 133 vs 133.0 |
| MLB (date) | NO Over +8 | 834 | 5.31% | 1.099 | 126 vs 120.1 |
| MLB (date) | YES Over −6 | 834 | 4.97% | 1.077 | 116 vs 107.8 |
| MLB (date) | YES Over 2.5 | 834 | 4.04% | 1.065 | 80 vs 76.4 |
| NHL (date, 3 seasons) | 10+ non-empty-net goals | 428 | 5.55% | 0.990 | 30 vs 30.8 |
| NHL (date, 3 seasons) | 2 or fewer | 428 | 4.90% | 1.037 | 23 vs 25.0 |
| NBA (date) | NO Over +25 | 49 | 6.69% | 1.101 | 4 vs 4.3 |
| NBA (date) | NO favourite +20 | 49 | 8.43% | 0.637 | 6 vs 6.2 |

Cross-game tail busts are independent to within sampling error. MLB shows a small same-date clustering (5–10% extra variance), plausibly shared weather. One booster per game, from different games, can be multiplied.

GB-145 found the same from the pricing side [R]: independent legs received 99–101% of their standalone multiplier; same-game legs received 92–96% and twice lowered the quote.

---

## 7. Price check against Dec 26 Kalshi asks

### 7.1 Pre-game legs only [M for hit rates; R for asks]

Anchors: WSH@MIN closed MIN −7, total 42.5 (kick 5:00 PM PT, the snapshot minute, so treated as pre-game); MEM@LAC MEM −8.5, total 220.5 (7:30 PM PT); UTA@LA and VGK@SJ total 6.5 (7:00 PM PT). Kalshi snapshot 5:00–5:03 PM PT. Lines are the ESPN/DraftKings values saved that day.

| Leg | Ask | Historical hit % (sample) | Lower bound | Hit − ask (pp) | Payout lift | Bust cost per unit of lift (λ) |
|---|---|---|---|---|---|---|
| NFL YES MIN over 7.5 | 98¢ | 97.16 (1,575 / 1,621, spread 6–8) | 96.24 | −0.84 | +2.0% | 1.40 |
| NHL YES Over 2.5 UTA@LA | 98¢ | 97.00 (582 / 600) | 95.31 | −1.00 | +2.0% | 1.48 |
| NFL YES Over 22.5 | 96¢ | 95.56 (2,025 / 2,119, total 41–44) | 94.60 | −0.44 | +4.2% | 1.09 |
| NFL NO WSH by 14.5+ | 97¢ | 95.43 (1,547 / 1,621) | 94.31 | −1.57 | +3.1% | 1.50 |
| NBA NO Over 251.5 MEM@LAC (k = 31) | 98¢ | 96.51 (332 / 344) | 94.00 | −1.49 | +2.0% | 1.73 |
| NBA NO MEM by 34.5+ (k = 26) | 98¢ | 95.64 (329 / 344) | 92.93 | −2.36 | +2.0% | 2.16 |
| NBA YES Over 192.5 MEM@LAC (k = 28) | 97¢ | 95.35 (328 / 344) | 92.58 | −1.65 | +3.1% | 1.53 |
| NFL NO Over 64.5 | 96¢ | 92.73 (1,965 / 2,119, total 41–44) | 91.55 | −3.27 | +4.2% | 1.78 |
| NHL NO Over 9.5 (total 6.5) | 92¢ | 92.33 (554 / 600) | 89.92 | +0.33 | +8.7% | 0.92 |
| NFL NO MIN by 23.5+ | 90¢ | 87.42 (1,417 / 1,621) | 85.71 | −2.58 | +11.1% | 1.19 |

λ = (1 − hit rate) ÷ ln(1 / ask). A fairly priced leg has λ ≈ 1. Above 1, the leg costs more win probability than the payout it adds.

- Nine of ten asks are above the historical hit rate, by a mean of about 1.7 points. Historical standard errors are about 0.5 points (NFL) and 1.1 points (NBA, NHL), so the NFL gaps are real and the others are suggestive.
- The asks are the posted asks. GB-145 RFQs paid independent legs 99–101% of the posted multiplier, so the RFQ does not recover the gap.
- The engine therefore reports `hit − ask` on every candidate and never describes a booster as edge unless the lower bound exceeds the ask.

### 7.2 In-play contamination of the GB-145 universe counts [M]

| Example quoted in the universe file | Start (PT) | State at the 5:00 PM snapshot | Pre-game hit rate at that rung |
|---|---|---|---|
| NBA TOR@ORL NO Over 235.5 at 98–99¢ | 4:00 PM | In play | Total 216.5, k = 19: 86.3% |
| NBA NOP@BKN NO Over 241.5 at 98¢ | 3:00 PM | In play, late | Total 225.5, k = 16: about 80% |
| NHL TB@FLA NO Over 9.5 at 97–99¢ | 3:00 PM | In play | — |
| NHL PIT@CAR 94¢, NYI@BOS 85¢ NO Over 9.5 | 4:00 PM | In play | 92.3% unconditional |

The "D26 90%+ / 95%+" counts in §2 of the universe file include live markets, which belong to the live cushion scanner (CLA-075), not to a pre-game booster engine. TT-12 recounts them with a start-time filter. The RFQ credit ratios compare each quote with the ask at that moment, so they still stand; live legs do explain the fast ask drift seen during that session (CBJ@WSH NO Over 9.5 went from 92¢ to 78¢ between rounds).

---

## 8. Sport-specific blowup vetoes

Status: **ENFORCE** = supported out of sample here or already a production gate; **SHADOW** = log and grade, do not act; **NOT SUPPORTED** = tested here and failed. No veto was tested conditional on the closing alt price, because that parquet was unreadable. A market that already prices a factor makes the veto redundant, so every SHADOW item has a conditional test queued.

### 8.1 NHL

| Code | Veto | Evidence [M unless tagged] | Status and action |
|---|---|---|---|
| NHL-G1 | Both starting goalies CONFIRMED by T−90 | Existing production gate BP-85 [R] | ENFORCE (already). Unknown = block. |
| NHL-G2 | Goalie quality: sum of the two starters' shrunk pre-game goals-against per shot ≥ 0.205 (worst tercile) | Over 9.5 rate 8.11% (n = 989) vs 4.95% best tercile (n = 988), z ≈ 2.9; Over 10.5 5.83% vs 2.85%. By season: 7.3 vs 3.9, 8.5 vs 4.9, 8.8 vs 7.8 (weak in 2026-27) | SHADOW. Proposed action: NO Over 9.5 and 10.5 demoted; use 11.5 or another game. |
| NHL-G3 | Scoring environment: both teams' last-10 mean goals ≥ 6.05 | Over 9.5 7.76% vs 5.88% (z ≈ 1.7); reversed in 2026-27 on 98 games | SHADOW. |
| NHL-G2+G3 | Both of the above | Over 9.5 8.89% (n = 450) vs 4.43% (n = 429), z ≈ 2.7; Over 10.5 6.78% vs 2.02%, z ≈ 3.5 | SHADOW, first in line for promotion. In the good cell NO Over 10.5 hits about 98%. |
| NHL-G4 | "Backup goalie" label | Both backups 7.97% vs both No.1 6.76%, difference 1.2 ± 1.4 | NOT SUPPORTED as a label. Use NHL-G2. |
| NHL-G5 | Back-to-back | 6.57% vs 6.73% for Over 9.5; Under 2.5 3.78% vs 3.09% (not significant) | NOT SUPPORTED. |
| NHL-G6 | Referee crew power-play index, top tercile | Over 9.5 5.10% vs 8.44% bottom tercile: the wrong sign, z ≈ 1.1, 419 games | NOT SUPPORTED. Shadow feature only (FBQ-823 covers it). |
| NHL-G7 | Empty-net exposure | An empty-net goal was scored in 205 of 600 games (34.2%). It created 88 of 346 two-plus-goal margins (25.4%) and 92 of 238 three-plus-goal margins (38.7%). It caused 8 of 46 Over 9.5 results and 19 of 110 Over 8.5 results (17%) | ENFORCE as a design rule: no puck-line NO at 1.5 or 2.5 (base rates 70–81%). Puck-line NO only at 3.5 (91–92%) or 4.5 (≈ 97%). |
| NHL-G8 | Overtime structure | 22.7% of games pass regulation and add exactly one goal; totals are odd 69.3% of the time. Of 18 Over 2.5 failures, 6 were 0–0 after regulation | ENFORCE as a pricing rule: the 10.5 rung adds 1.8 points over 9.5, the 11.5 rung adds 4.0 more. |
| NHL-G9 | xG (Evolving-Hockey) | One snapshot dated Dec 26; no as-of history | SHADOW: log team xGF/60 + xGA/60 and goalie GSAx each day (CLA-049). |

### 8.2 NBA

| Code | Veto | Evidence | Status and action |
|---|---|---|---|
| NBA-B1 | Line-relative rungs only | NO favourite by 24.5+ is 93.7% for spreads 0–4 but 83.5% for spreads of 9+ | ENFORCE. |
| NBA-B2 | Overtime | 15 of 344 games (4.4%) went to overtime, yet overtime games were 4 of 23 busts at total+25 (17%) and 5 of 40 at +20 | ENFORCE as a rung rule: full-game NO Over needs k ≥ 30 for a 95% claim. A close-spread "overtime trap" is NOT SUPPORTED here: games with a spread of 3 or less had 1 overtime in 86 against 14 in 258 for the rest, and NO Over +25 hit 94.2% vs 93.0% (TT-05 re-tests on full history). |
| NBA-B3 | Pace and defensive rating (Cleaning the Glass) | The feed is one season-to-date snapshot, so no as-of test. Proxy test: teams' season-to-date scoring minus the DraftKings total, terciles of 73 games: NO Over +20 hit 83.6 / 91.8 / 85.1, not monotone | NOT SUPPORTED on the proxy. SHADOW: log CtG offence, defence and last-two-week ratings daily; test conditional on the close (TT-06). |
| NBA-B4 | Very high totals (≥ 235) | n = 45: mean residual −5.9; YES Over −15 hit 71.1% vs 81.9% elsewhere (z ≈ 1.5) | SHADOW. Proposed: floors demoted one tier. |
| NBA-B5 | Early season | Total deviation 18.2 before Nov 12 vs 16.5 after | SHADOW. Proposed: offsets 10% wider in the first four weeks. |
| NBA-B6 | Late injury news | The anchor moves when a star is ruled out | ENFORCE through anchor freshness: re-read the main line inside T−90; recompute if the total moved 3+ points or the spread 2+. |

### 8.3 NFL and NCAAF

| Code | Veto | Evidence | Status and action |
|---|---|---|---|
| FB-W1 | Wind ≥ 15 mph, outdoor or open roof | Mean residual −1.4 (train) and −1.6 (test). YES Over −14: 81.4% vs 86.5% (train), 83.5% vs 88.4% (test); −21: 94.0 vs 95.5 and 93.4 vs 96.3. NO Over +21: 94.0 vs 92.7 and 96.7 vs 94.1 | ENFORCE for floors: no YES Over or YES team-total floor inside 21 points; at 21+ drop one tier. Ceilings gain 1–2.6 points. |
| FB-W2 | Temperature 25–39°F | NO Over +21: 90.9% vs 93.2% (train), 91.5% vs 94.8% (test); mean residual +1.5 and +1.4 | SHADOW (found among several weather cuts). Proposed: ceilings move one rung out. |
| FB-W3 | Dome or closed roof | Indoor NO Over +14 84.7% vs 83.4% outdoor low wind; floors equal | NOT SUPPORTED. No adjustment. |
| FB-W4 | Weather look-ahead | nflverse wind and temperature are game-time observations, so FB-W1/W2 are upper bounds on a forecast-based rule | TT-07 re-tests with T−3h forecasts. |
| FB-S1 | Line-relative rungs only | §4.1 spread-band table | ENFORCE. |
| FB-S2 | Overtime | 6.1% of games; 9.4% of NO Over +10 busts | No veto. Already inside the table. |
| FB-Q1 | Quarterback and inactives | A late scratch moves the anchor | ENFORCE through anchor freshness (inactives posted, anchor ≤ 30 minutes old). |
| CFB-1 | College variance | Deviations 14.6 / 15.7; a 95% NO Over needs k ≈ 24–28 against 24 in the NFL; NO favourite +28 is only 94.5% | ENFORCE: separate NCAAF table. |
| CFB-2 | Bowl opt-outs | CLA-062 [R] | ENFORCE: block when the opt-out list is unknown. |

### 8.4 Soccer

| Code | Veto | Evidence | Status |
|---|---|---|---|
| SOC-1 | Anchor on the Over/Under 2.5 no-vig price; NO Over 5.5 only when implied goals ≤ 2.3; YES Over 0.5 only when ≥ 3.2 | Poisson prior [U] | SHADOW until TT-09. |
| SOC-2 | xG: combined last-10 xG for both sides in the top decile blocks ceilings; bottom decile blocks floors | No local data [U] | SHADOW. |
| SOC-3 | Underdog spread NO (underdog wins by 1.5+ / 2.5+) only when the underdog's no-vig win price ≤ 20% | Prior [U] | SHADOW. |
| SOC-4 | Settlement scope (90 minutes plus stoppage; league matches only) | Kalshi rule text not read [U] | TT-13. |

### 8.5 MLB (2027)

| Code | Veto | Evidence | Status |
|---|---|---|---|
| MLB-P1 | Park factor: rungs scale with the total | Coors (n = 333) vs elsewhere: YES Over total−5 82.6% vs 90.2%; total−6 86.5% vs 95.3%; absolute NO Over 13.5 68.2% vs 86.1%. Line-relative ceilings nearly unchanged (total+8: 93.4% vs 94.7%) | ENFORCE: band-specific tables (§4.5); no absolute rungs. |
| MLB-P2 | Big favourites and run-line NO | NO favourite by 2.5+ 60.3% and by 4.5+ 78.5% when the favourite is ≥ 62% | ENFORCE: favourite-side NO only at 6.5+ (≈ 91–92%); underdog-side NO at 4.5+ (≈ 89–90%) is below the booster floor. |
| MLB-B1 | Bullpen fatigue and availability | No readable bullpen table | SHADOW (TT-10). |
| MLB-W1 | Wind and air density | CLA-032 [R] | SHADOW. |
| MLB-D1 | Line data hygiene | SBR "closes" include in-game prices for about 3% of games [R] | ENFORCE: clean file only. |

### 8.6 Audit of the existing BP-88 builder thresholds [M]

`research/live_snipe/tail_total_boosters.py` (BP-88, committed today as e5fe9f6c9; 1,281 lines; read only, not edited) already builds NO Over boosters for `KXNHLTOTAL`, `KXNBATOTAL` and `KXNFLTOTAL`. Its constants (lines 35–59) were checked against the tables above. "Worst admissible leg" means the lowest rung per game that passes the builder's line and margin tests.

| BP-88 rule (file line) | Measured | Verdict |
|---|---|---|
| NBA: line ≥ 255.5 and line − consensus total ≥ 25 (48–49) | Worst admissible leg hit 95.64% (329 / 344); 95.85% where the line floor binds (n = 241), 95.15% where the margin binds (n = 103) | Sound for a 95% claim on one season. Lower bound 92.9%. |
| NBA: veto when the consensus spread is 3 or less, "OT trap" (53) | Spread ≤ 3: 1 overtime in 86 games, NO Over +25 94.19%. Spread > 3: 14 overtimes in 258, 93.02% | Not supported. The veto removes a quarter of games for no measured gain. Keep it in shadow. |
| NBA: fast-pace veto (52) | Proxy test not monotone (NBA-B3) | Not supported on the proxy; shadow. |
| NFL: line ≥ 58.5 and margin ≥ 12 (54–55) | Worst admissible leg hit 86.29% all seasons and 84.64% in 2020–2026. At line 58.5: margin 12–14.5 gave 83.29% (n = 1,712), 15–17.5 gave 87.71%, 18–20.5 gave 91.11%, 21+ gave 93.47%. Offset 12 alone: 80.9% | **Too loose.** The 0.90 ask and model-probability tests are the only protection. Raise the margin floor to 19 for a 90% leg (91.0% all, 91.4% recent) and 24 for 95%. |
| NHL: consensus total ≤ 6.0 (36) | ESPN/DraftKings totals were 5.5 or 6.5 in all 139 matched games. NO Over 9.5 hit 86.84% at 5.5 (n = 38) and 91.09% at 6.5 (n = 101): −4.3 ± 6.2 points | Not supported, and it rejects about 73% of games. On Dec 26, 9 of 11 games carried 6.5, including all three pre-game 92¢ examples. Needs TT-02 before it stays a hard test. |
| NHL: dual-backup goalies veto (792) | 7.97% vs 6.76% Over 9.5, difference 1.2 ± 1.4 | Not supported as a label; replace with the goalie-quality number (NHL-G2). |
| NHL: high-penalty referee crew veto (40–42, 931) | Top-tercile crews had fewer Over 9.5 results (5.10% vs 8.44%) | Not supported; wrong sign on 419 games. |
| NHL: top-5 highest-event matchups by xG vetoed (39) | Not testable (one snapshot). Goal-based environment alone: z ≈ 1.7 | Shadow. |
| NHL: rung ≥ 9.5 (35) | 9.5: 92.33%; 10.5: 94.17%; 11.5: 98.17% | Keep, and price the 10.5 rung as worth 1.8 points over 9.5. |
| All: side spread ≤ 4¢ (59) | — | Consistent with §9.1. |

These are findings for the owner and the Bet Placer. No production file was changed by this brief.

---

## 9. Engine design

The design below generalises BP-88 from three NO-Over series to every tail family, replaces fixed constants with measured tables, and adds floors, spreads, team totals and period legs. It is a specification; BP-88 remains the only code.

### 9.1 Pipeline (read-only; emits candidates, places nothing)

1. **Universe.** Read the latest saved Kalshi market snapshot. Keep series in the eligible families (`KX*TOTAL`, `*SPREAD`, `*TEAMTOTAL`, `*WINMARGIN`, `*1HTOTAL`, `*1HSPREAD`, `*1QTOTAL`, `*1QSPREAD`, `KXNHL1P*`). Drop NCAAB/WCBB, YES-only NO sides, `*PRECISE` ladders with wide spreads, and non-sports events.
2. **Pre-game filter.** Scheduled start at least 10 minutes after the quote time. Live markets go to CLA-075.
3. **Anchor.** Main total and spread from the sharp-book feed, with the Kalshi main-market mid as a cross-check. Anchor age ≤ 30 minutes. Disagreement above 1.5 points (NBA), 1 point (NFL/NCAAF) or 0.5 goals or runs flags the candidate.
4. **Rung map.** Family, offset `k`, and (MLB) total band. Look up the table hit rate, sample size and Wilson lower bound from the sport table. NHL uses the current-season absolute table until TT-02 lands.
5. **Adjust.** Apply ENFORCE vetoes (block or demote). Attach SHADOW veto values without acting.
6. **Quote check.** Ask 0.90–0.985, spread ≤ 5¢, displayed size ≥ 5. Legs at 99–100¢ are excluded: about 1% of lift, and in GB-145 the best maker was absent on three of the six 99–100¢ additions tested [R].
7. **Independence.** One booster per game. No booster from a game already on the ticket. MLB: at most two boosters from one date (§6).
8. **Rank** (§10.2) and write `booster_candidates_<date>.jsonl` plus a shadow row for grading.

### 9.2 Probability rule

`p_table` is the empirical hit rate of the family at that offset. `p_lcb` is its Wilson 95% lower bound. `p_final = p_lcb` when the table has fewer than 1,000 games or is a single season; otherwise `p_final = p_table − 0.5` points. No Normal or Poisson extrapolation beyond the tabulated offsets.

### 9.3 Tiers

| Tier | Condition | Use |
|---|---|---|
| A | `p_lcb` ≥ 95% and no veto | Booster |
| B | 92% ≤ `p_lcb` < 95% and no veto | Booster when Tier A is exhausted |
| C | 90% ≤ `p_lcb` < 92% | Watch list; owner decision |
| — | `p_lcb` < 90% | Not a booster |

### 9.4 Stacking arithmetic

Independent boosters at true probability `p`, fairly priced (payout × 1/p each):

| p per booster | Boosters | All hit | At most one miss | Payout multiple |
|---|---|---|---|---|
| 0.92 | 3 | 0.779 | 0.982 | 1.284× |
| 0.95 | 2 / 3 / 4 | 0.903 / 0.857 / 0.815 | 0.998 / 0.993 / 0.986 | 1.108× / 1.166× / 1.228× |
| 0.97 | 3 / 4 / 6 | 0.913 / 0.885 / 0.833 | 0.997 / 0.995 / 0.988 | 1.096× / 1.130× / 1.201× |
| 0.98 | 4 / 6 / 8 | 0.922 / 0.886 / 0.851 | 0.998 / 0.994 / 0.990 | 1.084× / 1.129× / 1.175× |

- Guard rail: P(all boosters hit) ≥ 0.85. That is three legs at 95%, five at 97% or eight at 98%.
- In dollars: a $10 ticket quoted 1.31× returns $13.10. Three 95% boosters at full credit make it 1.527× ($15.27) and cut the win probability by a factor of 0.857. If each ask is 1.5¢ above the true rate, expected return falls about 4.6%, or $0.46 per $10 staked.
- Whether the one-miss collection pays the same 99–101% credit on an added leg was not measured in GB-145. Until CLA-076 measures it, the survival column "at most one miss" describes the boosters alone, not a protected ticket.

### 9.5 Capped-rung rule

When the safest rung for a game is unavailable, the engine moves to the next game or sport in rank order. It never proposes an inner rung on the same game. Example: NHL NO Over 11.5 is not listed or shows 99¢ with the best maker absent → skip that game; do not substitute NO Over 9.5.

---

## 10. Ranked booster candidate schema

### 10.1 Record (one per market side)

```json
{
  "candidate_id": "2026-12-26|KXNFLTEAMTOTAL-26DEC26WASMIN-MIN7|yes",
  "asof_utc": "2026-12-27T01:00:00Z",
  "sport": "NFL",
  "series": "KXNFLTEAMTOTAL",
  "event_ticker": "…",
  "market_ticker": "…",
  "side": "yes",
  "family": "team_total_floor_yes",
  "rung": 7.5,
  "start_utc": "2026-12-27T01:00:00Z",
  "pregame": true,
  "lead_min": 0,
  "anchor": {"total": 42.5, "fav_spread": 7.0, "fav": "MIN", "implied_team_total": 24.75,
             "source": "sharp_consensus", "captured_utc": "…", "age_min": 12, "kalshi_mid_gap": 0.5},
  "offset_k": 17,
  "table": {"id": "nfl_tt_yes_fav_v1", "n_games": 1621, "hits": 1575, "period": "1999-2026",
            "p_table": 0.9716, "p_lcb": 0.9624},
  "p_final": 0.9624,
  "quote": {"ask": 0.98, "bid": 0.95, "spread_c": 3, "size": 40, "quote_utc": "…"},
  "hit_minus_ask_pp": -0.84,
  "lift_pct": 2.0,
  "lambda": 1.40,
  "lambda_lcb": 1.86,
  "ev_ratio": 0.9915,
  "vetoes": [
    {"code": "FB-W1", "status": "ENFORCE", "value": {"wind_mph": 0, "roof": "dome"}, "result": "PASS"},
    {"code": "FB-Q1", "status": "ENFORCE", "value": {"inactives_posted": true}, "result": "PASS"},
    {"code": "FB-W2", "status": "SHADOW", "value": {"temp_f": null}, "result": "NA"}
  ],
  "veto_state": "PASS",
  "independence": {"game_key": "NFL|2026-12-26|WAS@MIN", "on_ticket_game": false, "slate_cluster": "NFL-W16"},
  "tier": "A",
  "rank": 1,
  "rfq": {"expected_credit": [0.99, 1.01], "requires_best_maker_check": true},
  "rules": {"protected_picks_ticket_required": true, "yes_player_prop": false, "prot_series_required": false,
            "ncaab_excluded": true, "dabble_slip_legs": 16, "capped_rung_action": "switch_game"},
  "notes": "Display only. No order, RFQ or stake is created by this record."
}
```

`veto_state` is one of PASS, DEMOTE, BLOCK, UNKNOWN. UNKNOWN on an ENFORCE veto is treated as BLOCK.

### 10.2 Ranking

1. Drop `veto_state` BLOCK or UNKNOWN, live markets, and anything failing the quote check.
2. Sort by tier (A, B, C).
3. Within a tier, sort by `p_final` descending. Hit probability comes first.
4. Break ties by `lambda_lcb` ascending, then by spread, then by size.
5. Keep the best candidate per game. Skip games already on the ticket.
6. Stop when P(all selected boosters hit), using `p_final`, would fall below 0.85.

### 10.3 Worked example: Dec 26 pre-game legs (§7.1), ranked

| Rank | Leg | Ask | p_table | p_lcb | Tier | λ | Comment |
|---|---|---|---|---|---|---|---|
| 1 | NFL YES MIN over 7.5 | 98¢ | 97.16 | 96.24 | A | 1.40 | Dome game; floor, the safer side |
| 2 | NHL YES Over 2.5 UTA@LA | 98¢ | 97.00 | 95.31 | A | 1.48 | Needs both goalies confirmed |
| 3 | NFL YES Over 22.5 | 96¢ | 95.56 | 94.60 | B | 1.09 | Same game as rank 1: only one may be used |
| 4 | NFL NO WSH by 14.5+ | 97¢ | 95.43 | 94.31 | B | 1.50 | Same game as rank 1 |
| 5 | NBA NO Over 251.5 MEM@LAC | 98¢ | 96.51 | 94.00 | B | 1.73 | One season of data widens the bound |
| 6 | NBA NO MEM by 34.5+ | 98¢ | 95.64 | 92.93 | B | 2.16 | Same game as rank 5 |
| 7 | NBA YES Over 192.5 MEM@LAC | 97¢ | 95.35 | 92.58 | B | 1.53 | Same game as rank 5 |
| 8 | NFL NO Over 64.5 | 96¢ | 92.73 | 91.55 | C | 1.78 | Ask 3.3 points above history |
| — | NHL NO Over 9.5 (UTA@LA, VGK@SJ) | 92¢ | 92.33 | 89.92 | — | 0.92 | Best price per unit of risk, but below the 90% floor on the bound |
| — | NFL NO MIN by 23.5+ | 90¢ | 87.42 | 85.71 | — | 1.19 | Not a booster |

After the one-per-game rule the list is: MIN over 7.5 (98¢), UTA@LA Over 2.5 (98¢), MEM@LAC NO Over 251.5 (98¢). Three legs add about 6.2% of payout at full credit ($0.62 on a $10 ticket at 1.00× base, or $0.82 at 1.31×) for a combined all-hit probability of about 0.91 on table rates (0.86 on lower bounds). The base ticket in GB-145 already held a WSH@MIN leg (Hockenson) and a MEM@LAC leg (Coward), so on that ticket only the NHL leg qualifies. That is how thin the pre-game Tier A supply was on one slate.

---

## 11. Freebuff backtest jobs

IDs are provisional (the newest queue file seen is FBQ-824; the queue owner assigns numbers). Every job: chronological split, event-clustered errors, pre-game quotes only, no NCAAB, report settlement and cash-out results separately, read parquet/CSV/JSON only.

| Job | Objective | Data | Split | Pass gate |
|---|---|---|---|---|
| TT-01 | Kalshi tail-quote calibration: hit rate vs last pre-start ask by series, side and ask band (90–92, 92–95, 95–97, 97–99) | `research/model_continuous/quote_time_log/log/*.parquet` joined by ticker to `research/forward_tracker/results.jsonl` and settled market results | By date, first two thirds vs last third | Cells with ≥ 300 events; report hit − ask ± SE. A series qualifies as a booster source when hit − ask ≥ −1.0 point at 95%+ |
| TT-02 | NHL tails conditional on the closing total and alt price: NO Over 8.5/9.5/10.5/11.5, YES Over 2.5/3.5, puck line 1.5–4.5 by moneyline band | `data/odds_api_historical/event_odds/sport=<nhl>/kind=close` and `close_alts`; box scores | Season by season | Table with ≥ 200 games per cell; replaces the unconditional §4.4 table |
| TT-03 | NHL vetoes conditional on the close: goalie quality (as-of), confirmed starter, last-10 environment, referee index, Evolving-Hockey xG | TT-02 panel + `reports/CLA-060_scripts/gctx.jsonl` method + referee history | Fit 2024–2026, test 2026-27 | Promote a veto only if it moves the NO Over 9.5 bust rate ≥ 1.5 points at z ≥ 2.5 in both periods after conditioning on the alt price |
| TT-04 | NHL empty-net and overtime microstructure: empty-net goal probability by score state at 57:00; share of puck-line and total busts created; odd/even rung values | Play-by-play 2023–2027 | Season by season | Reproduce 25% / 39% / 17% within 3 points; output a per-rung adjustment |
| TT-05 | NBA tails on full history with real market period lines: totals, spreads, team totals, 1H, 1Q; overtime share; early-season factor; close-spread overtime hypothesis | Odds API NBA closes and alts (CLA-041); line scores 2023–2027 | 2023–2025 vs 2025–2027 | ≥ 3,000 games; offsets for 90 / 95 / 97% with bounds ±1 point; replace the proxy anchors of §4.3 |
| TT-06 | NBA pace and defensive-rating veto, as-of, conditional on the close; rest, travel, stars out | Own play-by-play (garbage-time filtered) to rebuild CtG-style ratings as-of; daily CtG snapshots going forward | As TT-05 | Same gate as TT-03 |
| TT-07 | NFL: alt-price vs empirical offsets; wind ≥ 15 and 25–39°F using T−3h forecasts; 1H/1Q tails | Odds API NFL closes and alts (CLA-042); play-by-play quarter scores; archived forecasts if present | 1999–2019 vs 2020–2026 | FB-W1 survives with forecasts (floor gap ≥ 3 points at −14); FB-W2 survives a multiple-test correction or is dropped |
| TT-08 | NCAAF multi-season tails by spread band, conference tier, bowls and opt-outs | Odds API NCAAF closes (CLA-045) + scores 2021–2026 | 2021–2024 vs 2025–2026 | ≥ 3,000 games; separate FBS-vs-FCS table |
| TT-09 | Soccer build: NO Over 5.5/4.5, YES Over 0.5/1.5, 1H tails, underdog by 1.5+/2.5+ against closing Over/Under 2.5 and 1X2 bands; Dixon–Coles map; xG veto | Free match and closing-odds CSVs for the eligible leagues, 2015–2026, plus public xG (needs network access and the owner's approval) | By season | Calibration within 1 point at 90%+ and 95%+ on the last two seasons |
| TT-10 | MLB 2027 pre-build: band-specific and ratio rungs; park veto conditional on the close; bullpen fatigue; extra-inning share of tail busts; first-five-innings tails | `reports/CLA-046_scripts/sbr_clean.jsonl`, Odds API MLB when landed, Statcast | 2021–2023 vs 2024–2025 | Ratio rungs flat across total bands within 1.5 points |
| TT-11 | Booster stacking simulation on real December tickets: add the top-N ranked boosters per slate; survival and return with and without one-miss protection; credit 0.99–1.01 independent, 0.92–0.96 same-game | `data/real_kalshi_combos.jsonl` (settlement results only), TT-01 quotes | Dec 1–15 vs Dec 16–31 | Report change in win rate and dollars per $10 ticket; pass only if the win-rate loss matches the table within 2 points |
| TT-12 | Recount the GB-145 booster universe with a start-time filter; pre-game vs live by sport and ask band | `research/discovery/gb145_rfq_experiments/series_table.json` inputs and the raw snapshot | — | Corrected §2 table for the universe file |
| TT-13 | Settlement-scope audit from saved market rule text: overtime and shootout in NHL totals and spreads, NBA and NFL overtime, soccer 90 minutes | Saved market JSON (`rules_primary`) | — | One line per series; any regulation-only series gets its own table |
| TT-14 | BP-88 threshold replay: run the builder's rules over history and report the hit rate of every admitted leg by rule; test NFL margin floors 12 / 15 / 19 / 24, the NHL total ≤ 6.0 test and the NBA spread ≤ 3 veto | `research/live_snipe/tail_total_boosters.py` (read only), this brief's extracts, TT-02 and TT-05 panels | As per sport | A rule stays hard only if admitted legs hit ≥ 90% (lower bound) and the rule beats its absence by ≥ 1.5 points |

Related existing briefs: FBQ-823 (officials as tail filters) covers NHL-G6 and NBA crews; CLA-075 covers live cushions; CLA-076 covers RFQ credit, including the one-miss collection.

---

## 12. Caveats

- **No alt-line prices were read.** All hit rates are outcome frequencies against the main closing line. Whether Kalshi or sportsbook alt prices already embed each veto is untested.
- **NBA, NCAAF and the exact NHL table are one season to date** (344, 311 and 600 games). Lower bounds are wide; §4.7 shows them.
- **Line capture times are uncertified** for the ESPN/DraftKings lines (NBA, NCAAF, NHL subsample). A stale or post-news line would distort offsets.
- **NHL three-season figures are reconstructed** with empty-net rates borrowed from 2026-27; two games do not reconcile. The 10.5 rung is 0.4 points off on the season where it can be checked.
- **NBA 1H/1Q anchors are proxies** (total/2, total/4). Real period lines sit slightly off those values.
- **NFL weather fields are game-time observations**, not forecasts.
- **Kalshi settlement scope** (overtime, shootout, stoppage time) was assumed to follow the final score. TT-13 checks it.
- **The Dec 26 price check is ten legs from one evening.**
- **Veto tests were not corrected for multiple comparisons.** About 25 cuts were examined; the ones marked ENFORCE held in both chronological periods or are structural.
- **Soccer has no measured number in this report.**

---

## Appendix A — Extracts and how they were built

All under `research/claude_architect/reports/CLA-073_scripts/`:

| File | Rows | Content |
|---|---|---|
| `nfl.jsonl` | 7,504 | One row per NFL game with a line: season, week, scores, closing spread (positive = home favoured) and total, roof, temperature, wind, overtime |
| `nba27.jsonl` | 344 | NBA 2026-27 games: quarter scores, DraftKings total and home spread from ESPN `pickcenter` |
| `nhl_ga.jsonl` | 3,224 | NHL games 2024-25 to 2026-27: goals against by side and goalie ice time (overtime and shootout flags) |
| `nhl26_actual.jsonl` | 600 | NHL 2026-27 exact scores |
| `nhl_espn_odds.jsonl` | 163 | ESPN NHL scoreboard rows Nov 26–Dec 26 with the DraftKings total |
| `README.md` | — | Field notes and the jq definitions used |

Reused from other briefs: `CLA-046_scripts/sbr_clean.jsonl` (MLB), `CLA-062_scripts/gx.jsonl` (NCAAF), `CLA-060_scripts/gctx.jsonl` and `goalie_games.jsonl`, `CLA-068_scripts/games.jsonl` and `refs.jsonl` (NHL).

Core definitions (jq): a leg at integer offset `k` hits when `k ≥ kmin`, where `kmin = ceil(actual − anchor)` for ceilings and `floor(anchor − actual) + 1` for floors. Calibration takes the training share of `kmin ≤ k` as the prediction for each (family, k), keeps rungs with a prediction ≥ 0.90, and sums `hit − prediction` per test game for the clustered error.

## Appendix B — Rules compliance

No database, `-wal`/`-shm` file, port or live model was opened. No production file was edited. No bet, RFQ, commit or push was made. Files were written only under `research/claude_architect/reports/`. No secret was read or printed.
