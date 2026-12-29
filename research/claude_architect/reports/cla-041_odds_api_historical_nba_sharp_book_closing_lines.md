# CLA-041: Odds API historical NBA — sharp-book closing lines and player-prop alt floors: calibration and edge study

- **Author:** Claude Architect (Worker 6), 2026-12-26 PT.
- **Dataset state when read:** harvester running, Phase 2 on NFL (manifest 14:10 PT, harvest log 14:26 PT). All NBA Phase 2 pulls are complete.

## 0. Read this first

**No parquet query ran in this session.** `python3` and `duckdb` were both refused by the headless runner (the same fault CLA-008 §0 reported; the parallel runner still passes no Bash allow-list). Parquet is binary, so nothing inside the 3,117 NBA event files or the 4,250 NBA snapshot files was read. I did not look for a way round the refusal.

What that means for the brief:

| Asked for | Delivered |
|---|---|
| Vig-removed consensus, calibration curves by price band (85–98c), open→close predictiveness, book dispersion | **Not measured on the dataset.** Estimators, pre-declared tables and a runnable script are in §7–§8. A hand-computed worked example from the raw probe JSON (one player, nine books, four snapshots) is in §3 |
| Where alt-floor ladders are mispriced relative to the main line | A quantified reason the main line cannot price a floor to ±1 pp (§3.3, §4), and the test that settles it (§7, table L) |
| Which Kalshi stat/threshold/price cells hit above implied | The existing graded Kalshi evidence, re-read for this question (§5). No cell is above its price with an interval that excludes zero |
| Tables, plots, feature definitions | Feature definitions in §6. Scripts in `CLA-041_scripts/`. **No plot was rendered**; the plotting script is written and untested |

Every number carries one of CLA-008's labels: **[V]** read from a file in this run, **[C]** computed by hand here from [V] inputs, **[E]** projection, **[H]** hypothesis or design, **[U]** outside fact from memory, unverified.

### Findings

1. **The dataset cannot answer the Pinnacle half of the brief for props.** Event odds (props and all alternate ladders) are pulled with `regions=us` (`harvest_historical_odds.py:395`) [V]. Pinnacle appears only in `game_snapshots` (moneyline, spread, total). Circa and BetOnline are the only low-margin books in prop data, and Circa posted no points line for the star in the one probe I could read (§3.1).
2. **NBA alternate player-prop ladders exist for 78 events only** (Dec 15–26, 2026, Phase 1 close) [V]. Phase 2's `close_alts` for 3,039 NBA events holds alternate **spreads and totals** only (`:515`). There is no T-24h pull of alternate player props at all (`PROPS_OPEN`, `:71`), so open→close on alt floors is not in the dataset.
3. **No outcomes are in the dataset** (CLA-008 S11). Any calibration number needs a box-score join. With 78 events the 85–98c player-floor test resolves roughly ±2 pp at best and ±6 pp at worst (§7.3) [C].
4. **Main-prop hold is about 6.7%, and that alone makes a 90c floor's fair value uncertain by ±2.6 pp** depending on the de-vig method [C] (§4). At a Pinnacle-like 2.5% hold the same ambiguity is ±1.0 pp. For floors, a low-margin book matters because it bounds the de-vig error, whatever its information advantage.
5. **A main line does not pin down a floor.** Bovada's own two-sided ladder for one star implies σ ≈ 9.7 points. Extrapolating to a 20+ floor gives 90.8% at that σ and 94.7% at σ = 8.0, a 3.9 pp swing from one assumed parameter [C] (§3.3). Floor mispricing, if it exists, lives inside that swing, and only actual far rungs with outcomes can find it.
6. **Late movement on a star's main line was about +0.8 points in the last two hours in the one case read, worth about 1.0–1.3 pp at his 20+ floor** [C] (§3.2). The books that moved least sat 0.4–0.9 points below the leaders ten minutes before tip, so closing dispersion may partly measure lag.
7. **On the Kalshi side nothing is underpriced.** Kalshi asks at 0.95+ hit 94.6% against a 97.2% mean ask (−2.6 pp, CI −3.4 to −1.8, n = 5,713, 899 games) [V]. Among NBA YES floors, threes (+0.7 pp) and assists (+0.2 pp) sit at their price; rebounds (−1.7 pp) and points (−1.9 pp) sit below it; no interval excludes zero and all four lose after the fee (§5).
8. **One harvester parameter decides whether this study can ever be run properly.** Phase 3 (NBA prop ladders for 1,708 events) has not started and will pull `regions=us` again. Naming the books, Pinnacle included, before it starts is CLA-008's Change A; it is still not applied [V] (§9).

---

## 1. What is on disk for NBA [V]

Sources: `manifest.json` (14:10 PT), `research/odds_api_backfill/harvest.log`, `harvest_historical_odds.py`, directory listings.

| Pull | Window | Events | Files | Rows | Books | Markets |
|---|---|---:|---:|---:|---|---|
| P1 `close` | Dec 15–26, 2026 | 78 | 78 | 354,586 | US region | points, rebounds, assists, threes; **the four `_alternate` player ladders**; alt spreads, alt totals |
| P1 `open` | same | 78 | 78 | 89,714 | US region | main four props; alt spreads, alt totals (**no alt player props**) |
| P2 `close_alts` | 2024-25 season | 1,331 | 1,331 | 987,427 | US region | alt spreads, alt totals only |
| P2 `close_alts` | 2025-26 season | 1,327 | 1,327 | 1,335,998 | US region | same |
| P2 `close_alts` | 2026-10-19 to 12-14 | 381 | 381 | 356,437 | US region | same |
| `game_snapshots` | all of the above | 3,117 | about 4,250 | n/a | US + EU (Pinnacle present) | moneyline, spread, total at T-24h and close |

- File counts read by `ls`: `kind=close_alts` 3,039, `kind=close` 78, `kind=open` 78 [V].
- Row density [C]: P1 close 4,546 rows per event against 1,150 for P1 open. The 3,400-row difference is consistent with the alternate player ladders being present at close, but **I did not read a close file and the NBA probe did not request those markets** (zero `_alternate` player keys in `probe_nba_event.json`; the NFL probe shows eight books returning `player_*_alternate`) [V].
- "Open" is the first snapshot in a T-24h, 12, 8, 6, 3, 1h walk at which a player market exists (CLA-008 S5). In the probes for one game, 4 books had the star's points line at T-12h and 8 at T-6h [V].
- "Close" is the last 5-minute snapshot before T-60s (CLA-008 S7).

### 1.1 Answerability

| Question in the brief | Status | What is missing |
|---|---|---|
| Pinnacle vs others on game lines, T-24h and close, three seasons | **Answerable now** (3,117 events) | Final scores for calibration |
| Calibration of alt spread/total ladders at 85–98c, US books | **Answerable now**, best-powered cell (3,039 events) | Final scores |
| Pinnacle on alt spread/total ladders | Not answerable | Pinnacle is not in event odds |
| Alt player-prop floors at close, US books + Circa + BetOnline | Answerable for **78 events** | Box scores; power is low |
| Pinnacle on player props, main or alt | Not answerable | Not pulled. Whether Pinnacle serves historical NBA alt player props at all is [U] |
| Open→close on alt player floors | Not answerable | No open pull of `_alternate` markets |
| Open→close on main player props | Answerable for 78 events | — |
| Book floor vs Kalshi floor ask | Answerable for Dec 15–26 by joining `research/forward_tracker/log.jsonl` | Look-ahead caveat: book close is later than most logged Kalshi quotes |

---

## 2. Method

### 2.1 Price conversions

American odds a to raw implied q: q = |a| / (|a| + 100) for a < 0, and 100 / (a + 100) for a > 0. Overround v = q_over + q_under − 1.

Three de-vig maps are computed side by side, because §4 shows the choice moves a floor by more than the effect being measured:

| Name | Fair probability of the favourite side |
|---|---|
| Proportional | q_f / (q_f + q_d) |
| Additive | q_f − v / 2 |
| Power | q_f^k with k solving q_f^k + q_d^k = 1 |

### 2.2 Consensus

Per (event, player, stat, line): median across books of the proportional no-vig Over probability, at least two books, quotes on rows with `snapshot_ts < commence_time`. Reported twice: all quotes, and quotes whose `book_last_update` is within 10 minutes of the snapshot (prop feeds refresh slower than game lines; CLA-008 S10).

Books do not share a line, so the consensus is formed on an **implied median**, not on a probability:

`m_book = line + (nv_over − 0.5) / s`, where s is the local slope of the survival curve in probability per point. s comes from a two-sided ladder where one exists (Bovada, §3.3) and from a stat-specific σ otherwise.

### 2.3 Clustering

Rungs on one player are nested events and players in one game share pace, blowout and overtime. The unit is the game. All intervals are 2,000-draw game-clustered bootstraps, seed 20261226, as in CLA-008.

---

## 3. Worked example from the raw probes [V][C]

**One player in one game. It checks the method and sizes the effects; it estimates nothing.** Shai Gilgeous-Alexander points, Atlanta–Oklahoma City, tip 2026-12-21 00:10Z. Snapshots 12:05Z, 18:05Z, 22:05Z (`_probes/probes/open_*.json`) and 00:00Z (`_probes/probe_nba_event.json`). Book attribution is by byte offset within each file. The outcome is not in the dataset and is not used.

### 3.1 Close snapshot (T-10m): eight books

| Book | Line | Over | Under | Overround | No-vig Over | Implied median |
|---|---:|---:|---:|---:|---:|---:|
| FanDuel | 31.5 | −122 | −104 | 5.94% | 0.5188 | 31.97 |
| DraftKings | 32.5 | −110 | −116 | 6.08% | 0.4938 | 32.34 |
| Caesars (`williamhill_us`) | 32.5 | −106 | −125 | 7.01% | 0.4809 | 32.02 |
| BetOnline | 31.5 | −122 | −106 | 6.41% | 0.5164 | 31.91 |
| BetMGM | 31.5 | −115 | −115 | 6.98% | 0.5000 | 31.50 |
| BetRivers | 31.5 | −115 | −118 | 7.62% | 0.4970 | 31.43 |
| Bovada | 31.5 | −130 | +100 | 6.52% | 0.5306 | 32.26 |
| Fanatics | 31.5 | −120 | −110 | 6.93% | 0.5101 | 31.75 |
| **Mean** | | | | **6.69%** | | **31.90** (SD 0.33, range 0.91) |

- Implied median uses s = 4.0 pp per point, Bovada's own slope between 31.5 and 32.5 (§3.3).
- **Circa listed the player's assists (5.5), rebounds (4.5) and threes (1.5) but no points line** at T-10m [V]. In this one case the sharpest book in the prop data is absent from the market the Protected boosters use most.
- Main-prop overround of 5.9–7.6% compares with 2.49% (Pinnacle), 3.63% (Circa) and 4.13% (DraftKings) on moneylines in the same slate (CLA-008 §3.2).
- At the shared 31.5 line, six books span 0.4970–0.5306 no-vig: a 3.4 pp range, SD 1.25 pp [C].

### 3.2 Path of the implied median

| Snapshot | Books quoting | Consensus median | Cross-book SD | Notes |
|---|---:|---:|---:|---|
| T-12h | 4 | 31.21 | — | FanDuel, DraftKings, Caesars, BetOnline. BetMGM, BetRivers and Bovada listed the game with no line for him |
| T-6h | 8 | 31.45 | — | |
| T-2h | 8 | 31.13 | 0.22 | BetRivers alone was high at 31.67 |
| T-10m | 8 | 31.90 | 0.33 | Seven books moved up; BetRivers ticked down to 31.43 |

Per-book implied median, T-2h → T-10m [C], with the posted line [V]:

| Book | Line | Median | Change |
|---|---|---|---:|
| Bovada | 31.5 → 31.5 (ladder re-priced) | 30.99 → 32.26 | +1.27 |
| DraftKings | 31.5 → 32.5 | 31.08 → 32.34 | +1.26 |
| Caesars | 31.5 → 32.5 | 31.07 → 32.02 | +0.95 |
| FanDuel | 30.5 → 31.5 | 31.10 → 31.97 | +0.87 |
| BetOnline | 30.5 → 31.5 | 31.14 → 31.91 | +0.77 |
| Fanatics | 31.5 → 31.5 | 30.99 → 31.75 | +0.76 |
| BetMGM | 30.5 → 31.5 | 31.01 → 31.50 | +0.49 |
| BetRivers | 31.5 → 31.5 | 31.67 → 31.43 | −0.24 |

Readings, all [C] and all n = 1:

- The consensus moved **+0.77 points in the last two hours** after moving nothing net from T-12h to T-2h.
- BetRivers barely changed from T-6h on (31.60, 31.67, 31.43) while the other seven dipped at T-2h and then rose past it. It was the outlier at T-2h and the market moved to it.
- Dispersion rose into the close (SD 0.22 → 0.33). The low end at close is the two books that moved least. One snapshot cannot say whether they disagree or lag; I did not read their quote ages. A closing dispersion feature therefore has to be split by quote age before it is read as disagreement.
- At the 20+ floor the slope is 1.4–1.7 pp per point (§3.3), so the late move is worth **about 1.0–1.3 pp** there. Kalshi's spread on Protected legs is 4.90c and on standard legs 2.29c (CLA-037 §2.3) [V]. A typical late main-line move is therefore smaller than the cost of crossing the Protected spread.

### 3.3 The one two-sided ladder: Bovada, T-10m

Bovada posts Over and Under at every rung inside its `player_points` market [V]. Proportional de-vig [C]:

| Rung | Over | Under | Overround | No-vig Over |
|---:|---:|---:|---:|---:|
| 27.5 | −290 | +210 | 6.62% | 0.6974 |
| 28.5 | −230 | +170 | 6.73% | 0.6530 |
| 29.5 | −190 | +145 | 6.33% | 0.6161 |
| 30.5 | −160 | +120 | 6.99% | 0.5752 |
| 31.5 | −130 | +100 | 6.52% | 0.5306 |
| 32.5 | −110 | −120 | 6.93% | 0.4899 |
| 33.5 | +110 | −145 | 6.80% | 0.4459 |
| 34.5 | +130 | −170 | 6.44% | 0.4085 |
| 35.5 | +150 | −200 | 6.67% | 0.3750 |
| 36.5 | +180 | −245 | 6.73% | 0.3346 |
| 37.5 | +210 | −290 | 6.62% | 0.3026 |

- Overround is flat at 6.3–7.0% across rungs from 30% to 70%. Bovada holds the same margin per rung here.
- The ladder stops at 70%. **No player-prop quote in the NBA close probe is priced −300 or shorter** [V]. The 85–98c region simply is not in main-prop data; it exists only in the `_alternate` markets.
- Normal fit by probit on the end rungs: (37.5 − 27.5) / (0.517 + 0.517) gives **σ ≈ 9.7**, median about 32.4 [C]. Central slope 4.07 pp per point.

Extrapolating that ladder down to Kalshi-style floors [C]:

| Floor | Book-implied σ = 9.7 | σ = 8.0 [U: typical game-to-game SD for a scorer at this level] | Swing | Slope, pp per point |
|---|---:|---:|---:|---:|
| 25+ | 79.2% | 83.8% | 4.6 pp | 2.9–3.1 |
| 20+ | 90.8% | 94.7% | 3.9 pp | 1.4–1.7 |
| 15+ | 96.8% | 98.7% | 2.0 pp | 0.4–0.8 |

This is the central methodological result of the run. A floor derived from the main line inherits a 2–5 pp uncertainty from the dispersion assumption, which is larger than every calibration gap ever measured in this repo at 80–95c (about 1 pp, §5). Two forces push in opposite directions and the example cannot separate them:

- The central rungs imply a wider distribution than box scores usually show, which is what a book shading far rungs toward the middle would produce. That would make book floors **too cheap**, floor YES underpriced.
- The real left tail is not normal. First-half exits (1.17% of finalised Protected markets), blowout benching and foul trouble add mass below the floor that a symmetric σ does not contain (CLA-037 §2.3, §3) [V]. That makes a normal-σ floor **too rich**.

Table L in §7 measures which dominates, by stat and rung.

---

## 4. De-vig error at floor prices [C]

Take a true 90% floor quoted two-sided with overround v. The book may spread its margin proportionally (favourite quoted 0.90 × (1 + v)) or evenly (0.90 + v/2). If the analyst uses the other map:

| Overround | Book quotes, proportional | Book quotes, additive | Error if the wrong map is used |
|---|---:|---:|---|
| 6.7% (main props, §3.1) | 0.9603 | 0.9335 | −2.5 pp / +2.7 pp |
| 4.1% (DraftKings moneyline) | 0.9369 | 0.9205 | −1.6 pp / +1.6 pp |
| 2.5% (Pinnacle moneyline) | 0.9225 | 0.9125 | −1.0 pp / +1.0 pp |

Consequences:

1. **At prop hold, the de-vig map is the measurement.** A calibration curve for 85–98c built with one map can show a ±2.5 pp "bias" that is purely the map. Table D in §7 therefore fits the map on outcomes instead of assuming it: it estimates the exponent k of the power map per book and stat on the first half of dates and scores on the second.
2. **Most alternate player ladders are one-sided** (Over only) [U for NBA; CLA-008 flagged it as an assumption]. A one-sided rung has no observable overround. The usable anchor is the same book's two-sided main line: `alt_hold_at_main = raw_alt_over(main line) − nv_main_over`. How that hold is spread down the ladder is what table D estimates.
3. **This is the concrete case for Pinnacle and Circa on ladders.** Their value at a floor is a tighter bound on fair, by a factor of about 2.5 against retail prop hold.

Break-even on the Kalshi side for comparison [C]: the taker fee implied by the tracker's own tables is 0.07 × p × (1 − p) (band 0.90–0.95: hit − ask −0.8 pp, EV −1.3c; band 0.95+: −2.6 pp, −2.8c) [V]. A floor bought at 0.85 / 0.90 / 0.95 / 0.98 needs a true hit rate of 85.9% / 90.6% / 95.3% / 98.1%. A book-derived fair value has to be trusted to better than the 0.1–0.9c fee before it can justify a buy; at prop hold it is trusted to ±2.6 pp.

---

## 5. Mapping to Kalshi NBA floor legs: what the graded record says [V]

The book dataset cannot yet rank stat/threshold/price cells (§1.1). The Kalshi-side record can, and it is the base rate any book feature has to beat.

### 5.1 Forward tracker, all logged NBA YES floors (`report_2026-12-26.md`; 111 NBA games, game-clustered CIs)

| Stat | n | Hit | Mean ask | Hit − ask | EV per contract after fee |
|---|---:|---:|---:|---|---|
| Threes YES | 1,185 | 0.818 | 0.811 | **+0.7 pp** [−1.3, +2.7] | −0.3c [−2.4, +1.7] |
| Assists YES | 978 | 0.839 | 0.837 | **+0.2 pp** [−2.1, +2.5] | −0.7c [−3.0, +1.6] |
| Rebounds YES | 1,681 | 0.817 | 0.834 | −1.7 pp [−3.6, +0.1] | −2.7c [−4.5, −0.9] |
| Points YES | 1,314 | 0.790 | 0.809 | −1.9 pp [−4.1, +0.5] | −2.9c [−5.2, −0.6] |

### 5.2 By price band, all sports and sides (955 games)

| Ask band | n | Hit | Mean ask | Hit − ask | ROI |
|---|---:|---:|---:|---|---:|
| 0.85–0.90 | 5,441 | 0.862 | 0.871 | −0.9 pp [−1.8, −0.0] | −1.9% |
| 0.90–0.95 | 6,489 | 0.913 | 0.920 | −0.8 pp [−1.6, +0.0] | −1.4% |
| **0.95+** | 5,713 | 0.946 | 0.972 | **−2.6 pp [−3.4, −1.8]** | −2.8% |

The 0.95+ band is the only one the tracker flags as a real negative edge. For a booster programme that targets "95%+" legs this matters more than any stat ranking: **the legs priced like near-locks are the most over-priced ones on the board.** A 97c ask has realised about 94.6%.

### 5.3 Placed Protected YES legs, Dec 21–25 (CLA-037 §2.2; selected legs, 4–5 slates)

| Family | Ask 0.80–0.89 | Ask 0.90–0.99 | Wilson 95%, 0.90–0.99 |
|---|---|---|---|
| Threes | 48/55 = 87.3% | 38/41 = 92.7% | 80.6–97.5% [C] |
| Rebounds | 63/72 = 87.5% | 107/118 = 90.7% | 84.1–94.7% |
| Assists | 32/36 = 88.9% | 43/50 = 86.0% | |
| Points | 40/54 = 74.1% | 27/34 = 79.4% | 63.2–89.7% |

### 5.4 Reading

- The stat ordering agrees across both sources: **threes and assists at or near price, rebounds slightly below, points clearly worst.** Two sources on overlapping dates are not independent confirmation, and no cell has an interval above zero.
- Points floors are the family the Dec 26 booster block used for all 12 legs (CLA-037 §1) and the family where the star's own book market was thinnest among sharp books in §3.1.
- Historical book ladders have already been tested as a fair value for these legs: FBQ-697 (83,314 alt-ladder YES legs at 80–95c, 1,272 games) found only a heavy-juice shade improved on the de-vigged close, by dBrier +0.0004, and nothing passed against real Kalshi asks [V].
- **No stat/threshold/price combination is shown to hit more often than its implied probability.** The honest ranking for boosters today is "least over-priced": threes and assists floors at 0.85–0.94, with the 0.95+ band avoided unless the leg clears a separate test.

Threshold-level cells (10+, 15+, 20+ points and so on) are not tabulated in any file I could read as text. Table K in §7 produces them from `forward_tracker/results.jsonl` joined to the Dec 15–26 book ladders.

---

## 6. Feature definitions

All are computable from `event_odds` and `game_snapshots` rows with `snapshot_ts < commence_time`. Names are proposals for a shadow log; nothing here is wired to production.

| Feature | Definition | Source rows | Use |
|---|---|---|---|
| `nv_over_{book}` | Proportional no-vig Over probability on the book's main line | main props | Base input |
| `m_{book}` | Implied median: `line + (nv_over − 0.5) / s_stat` | main props | Puts books with different lines on one scale |
| `cons_median`, `n_books` | Median of `m_book` across books; count | main props | Player-stat centre |
| `disp_median_sd_fresh` | SD of `m_book` over quotes updated within 10 minutes | main props | Disagreement |
| `stale_share` | Share of books whose quote is older than 10 minutes or whose `m_book` is more than 0.4 from consensus and unchanged since the prior snapshot | main props, two snapshots | Separates slow feeds from disagreement (§3.2) |
| `median_move_open_close` | `cons_median(close) − cons_median(first snapshot)`, with the first snapshot's own lead time kept as a covariate | open + close | Movement |
| `ladder_sigma_{book}` | Probit slope of a two-sided ladder: `(x_hi − x_lo) / (Φ⁻¹(nv_lo) − Φ⁻¹(nv_hi))` | Bovada-style ladders | Book-implied dispersion |
| `z_floor` | `(cons_median − (k − 0.5)) / sigma_stat` for a Kalshi "k+" leg | main props | How deep the floor is |
| `floor_ratio` | `k / cons_median` | main props | The CLA-037 whitelist ratio, on a market-based centre |
| `floor_p_main` | `1 − F(k − 0.5)` under a discrete distribution centred on `cons_median` with empirical dispersion for the stat | main props + fitted dispersion | What the main line says the floor is worth |
| `floor_p_alt_{book}` | The book's alt rung at `k − 0.5`, de-vigged with the fitted power map | `_alternate` ladders | What the ladder says |
| `alt_hold_at_main` | `raw_alt_over(main line) − nv_main_over`, same book | both | One-sided ladder hold |
| `ladder_gap` | `floor_p_alt − floor_p_main` | both | **The ladder-vs-main mispricing measure** |
| `kalshi_gap_ask`, `kalshi_gap_mid` | `floor_p_alt_cons − kalshi_ask` (or mid) at the same threshold | ladders + tracker log | Edge candidate |
| `blowout_p` | No-vig probability the final margin exceeds 19.5 either way, read off the alt-spread ladder | `close_alts` | Star-minutes risk. Available for 3,039 games |
| `low_total_p` | No-vig probability the total lands 15 or more under the main number, from the alt-total ladder | `close_alts` | Scoring-environment risk for points and threes floors |
| `pin_ml_move` | Pinnacle no-vig moneyline change, T-24h → close | `game_snapshots` | Game-level news proxy |
| `pin_minus_us_total` | Pinnacle main total minus median US total at close | `game_snapshots` | Tests CLA-008 hypothesis H-T1 |

`blowout_p` and `low_total_p` are the two features this dataset supports at full power today. They come from game ladders, need no Pinnacle, and attach to every floor leg in three seasons once box scores are joined.

---

## 7. Pre-declared tables and tests

Script: `CLA-041_scripts/q01_cla041_tables.py`. In-memory DuckDB over parquet; opens no database file; writes CSVs beside itself. **Untested.**

| Table | Content | Sample |
|---|---|---|
| I | Inventory: events, books, markets, rows per kind; share of alt player rungs that are one-sided; rungs per raw-price band 0.85–0.90, 0.90–0.94, 0.94–0.96, 0.96–0.98 by stat and book | all |
| G1 | Game lines: overround by book and market at close; gap to Pinnacle (mean, mean absolute, p90) | 3,117 events |
| G2 | Pinnacle T-24h → close move against the same move at each US book; regression of closing result on the move (needs scores) | 3,117 |
| G3 | Calibration of alt spread and alt total rungs by favourite-side band, three de-vig maps, one rung per game-market-side nearest the band midpoint | 3,039 |
| P1 | Main props: overround, `cons_median`, `disp_median_sd_fresh`, `stale_share` by stat and book | 78 |
| P2 | `median_move_open_close` by stat and lead-time bucket; share of moves over 0.5 and 1.0 points | 78 |
| L | `ladder_gap` by stat, `z_floor` bucket and book: is the alt rung richer or cheaper than the main line implies | 78 |
| D | Fitted power-map exponent k per book and stat (needs outcomes); calibration of `floor_p_alt` by band under each map | 78 |
| K | Kalshi cells: stat × threshold × ask band, hit, ask, `floor_p_alt_cons`, paired Brier of book vs Kalshi mid | Dec 15–26 |

### 7.1 Primary endpoints (one per family)

- **Game ladders:** hit − no-vig (proportional) on favourite-side alt spread and total rungs in [0.85, 0.98), consensus of at least two books, by season. Same decision rule as CLA-008 §5.4.
- **Player floors:** hit − `floor_p_alt_cons` on Over rungs with consensus in [0.85, 0.98), pooled over the four stats. Labelled TOO SHORT whatever it shows (12 slate days).

Everything else is secondary and gates nothing.

### 7.2 What would count as a usable result

| Result | Action |
|---|---|
| `ladder_gap` has a consistent sign for a stat across at least 60 of 78 games and outcomes side with the ladder | Use the alt rung, not the main line, as the book fair for that stat; buy Phase 3 ladders to confirm |
| Fitted k differs from 1 by more than its interval, same direction in both date halves | Adopt the power map for that book; this is FBQ-697's heavy-juice shade made explicit |
| `blowout_p` in the top quintile lowers points-floor hit rates by 2 pp or more at fixed `z_floor`, both seasons | Add as a gate in the CLA-037 whitelist shadow log |
| K shows a cell with hit − ask above zero | Hypothesis only. Twelve dates cannot support it |

### 7.3 Power [C]

| Test | Games | Half-width at p ≈ 0.90 |
|---|---:|---|
| Game ladders, one season | about 1,330 | ±1.6 pp per tail; tighter pooling the four tails |
| Game ladders, all Phase 2 | 3,039 | ±1.1 pp per tail |
| Player floors, Dec 15–26, games as units | 78 | ±6.7 pp |
| Same, if about ten players per game are close to independent | 78 | ±2.1 pp |
| Player floors after a Phase 3 pull | 1,708 | ±1.4 pp (games) to ±0.5 pp |

The 78-event sample can find a 3 pp miscalibration and cannot find a 1 pp one. The effects seen on Kalshi are about 1 pp outside the 0.95+ band.

---

## 8. Scripts

`research/claude_architect/reports/CLA-041_scripts/`:

| File | Purpose | Status |
|---|---|---|
| `q01_cla041_tables.py` | Tables I, G1 (moneyline only), P1, P2, L with no extra input; G3 (alt spreads) with `--scores`; D with `--boxscores` | Untested |
| `q02_cla041_plots.py` | Three PNGs from q01's CSVs: reliability by band and de-vig map, `ladder_gap` by band, median move by lead time | Untested, nothing rendered |
| `check_hand_arithmetic.py` | Standard-library recomputation of every [C] number in §3–§4 and §7.3 from the quotes typed into the file | Untested |

**Not implemented:** table G2, the spread/total parts of G1, the alt-total half of G3, and table K. K needs a Kalshi ticker parser (player, stat, threshold) that must be checked against `forward_tracker/log.jsonl` first; I could not read that file's rows in this run. In q01 the main-line model uses an assumed dispersion, σ = A × √(line + 1), flagged [H] in the code; table L is the test of that assumption, and `ladder_gap` should be read as "alt rung against this prior" until a fitted dispersion replaces it.

Run order: `check_hand_arithmetic.py`, then `q01` without optional inputs, then with them, then `q02`.

---

## 9. Actions for the owner

| # | Action | Why now | Cost |
|---|---|---|---|
| 1 | Fix the parallel runner's allow-list (`run_claude_parallel.py`; CLA-008 §0) and re-queue the execution half of this brief | Two briefs on this dataset have now shipped without a single query | none |
| 2 | Apply CLA-008 Change A before Phase 3 starts: `bookmakers=pinnacle,circasports,betonlineag,draftkings,fanduel,betmgm,williamhill_us,betrivers,fanatics,bovada` on event odds | Phase 3 is the only pull of NBA player ladders at scale (1,708 events). Without the change it repeats §1's gap for Pinnacle | none if done first [E]; CLA-008 put a later supplement at up to about 0.6M credits |
| 3 | Probe one Dec game with `bookmakers=pinnacle` and the four `_alternate` player markets | Whether Pinnacle returns them is [U]. If it returns main props only, the plan in §6 still works through `m_book` | under 150 credits [E] |
| 4 | Add a T-3h or T-6h pull of the `_alternate` player markets to Phase 3 | Without it, open→close on floors stays unmeasurable | about doubles Phase 3 NBA ladder cost [E] |
| 5 | Build NBA final-score and box-score files from read-only exports | Unlocks G2, G3, D on data already paid for | Freebuff task |

---

## 10. Known weaknesses

- **Nothing in §3–§4 is a dataset result.** It is one player in one game, typed from grep output and de-vigged by hand. Arithmetic slips are possible; `check_hand_arithmetic.py` recomputes all of it.
- **The claim that P1 close holds alternate player ladders rests on the harvester's market list and row counts**, not on a file read.
- σ = 8.0 in §3.3 and the one-sidedness of NBA alt player ladders are from memory.
- §5 reuses tables from two earlier reports whose samples overlap in dates; selection effects in the placed-leg table are unquantified.
- The scripts have never run. Likely first-run faults: column types across files in `event_odds`, player-name matching to box scores, and Kalshi ticker parsing for thresholds.
- Not done: no SQLite file opened, no production code edited, no daemon touched, nothing committed or pushed. Files written: this report and `CLA-041_scripts/`.
