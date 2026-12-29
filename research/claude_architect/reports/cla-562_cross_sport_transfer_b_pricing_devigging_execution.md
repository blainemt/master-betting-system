# CLA-562 — Cross-Sport Transfer: B. Pricing, Devigging & Execution

Claude (Chief Quant & Pre-Live Auditor) · 2026-12-28, about 02:20–02:45 AM PT · research only: no bets, no RFQs, no database opened, no production file edited, no Dec 27+ results opened.

Reference: `research/discovery/external_models_gap_audit_2026-12-23.md:29–33`, section "B. Pricing, Devigging & Execution", items 5–8. Earlier same-topic work: CLA-188, CLA-191 (walk-forward, mostly MLB/NFL/NBA), CLA-281 (prototype), CLA-545 (tight-liquidity cross-sport).

## Executive summary

1. **Median-to-mean inversion (item 5) only partly carries over, and only to game totals.** On a line-centred normal, the gap between mean and median is 0.10 SD in MLB, 0.04 in NFL totals and under 0.035 elsewhere. Shifting the centre to the mean removes about half of MLB's error on NO-over ceilings (−1.92 → −1.02 pp) and about a third of NFL's (−1.25 → −0.86). A line-relative residual table removes all of it: MLB +0.51, NFL +0.09. So the right fix is the shape of the distribution, not just its location. NFL spreads are symmetric: there the normal is calibrated (+0.01 pp) and the table is too cautious (+0.86).
2. **Re-pricing player-prop rungs from the near-50% rung loses to each rung's own tight mid in every sport we can test** (NBA, NHL, NCAAB): Brier is worse by +5.5, +8.1 and +2.1 ×10⁻⁴. A Poisson inversion for NBA points over-claims by 7–10 pp. Rule: the leg probability is the tight mid. NFL, NCAAF and MLB props have no tracker history, so they are untested.
3. **The maker "optimism tax" (item 7) is adverse selection, not free money.** Pooled over all bids, legs hit 1.61 pp above the bid (z 5.2). Counting only bids a later quote would have filled, the edge is −1.30 pp (strict fill) or +0.07 pp (loose fill). Fills came after a mean −2.74-point move, and the filled legs match their last mid (+0.31 pp). NCAAB is worst (−4.16 pp). NHL is the one positive cell, and it repeats the known NHL points-NO underpricing.
4. **Weighting recent movers (item 6) and fading or following moves (item 8) do not transfer.** No sport gains from blending the first and last quotes. After a 3-point move the first mid is wrong in the direction of the move (NBA falls −5.05 pp, NCAAB rises +6.56 pp, z 3.6), but the last mid is calibrated. A walk-forward move shift loses in NBA (z +2.0, worse). Rule: re-quote and use the last mid.
5. **Execution cost is the leverage that matters.** Sixteen tight legs bought at the ask pay 0.85× (NBA, NHL) or 0.81× (NCAAB) of the mid payout. Example: a $10 ticket of sixteen 93c legs pays $31.94 at mid and about $27.34 at the ask. On Kalshi quotes the power devig matches the mid; proportional devig under-claims by 0.9–1.6 pp.
6. **Zero promotions.** There are three shadow leads: S562-1, a per-sport tail-total arm selector (MLB/NFL/NHL totals use the table); S562-2, a rolling NHL total SD instead of the fixed 2.2, which touches the NHL NO Over 9.5 booster; and S562-3, pre-bet audit fields (move tag, ticket ask/mid ratio, a maker-edge field fixed at 0).

---

## 1. Verdict by idea × sport

"Mid" means the tight Kalshi mid (width 5c or less). "Table" means a line-relative empirical residual table fit on earlier data. All numbers are walk-forward unless marked.

| Idea | NBA | NFL | NHL | NCAAB (research only, never on live tickets) | NCAAF | MLB |
|---|---|---|---|---|---|---|
| 5a Median vs mean, **game totals** | No-op (gap 0.02 SD; CLA-188 normal fine) | **Shape fix**: normal ceilings −1.25 pp, mean shift −0.86, table +0.09 | **Scale**, not location: fixed SD 2.2 over-claims +4 ceilings −5.2 pp in a 139-game window; season SD 2.30–2.35 | No-op (ceilings −0.23); floors +0.68 too cautious | Too little data (4 test dates); CLA-281: normal floors +3.0 | **Shape fix**: normal ceilings −1.92, mean shift −1.02, table +0.51 |
| 5a′ **Spreads / margins** | CLA-281: normal over-rates alt spreads about 3 pp → table | Normal calibrated (+0.01); table too cautious (+0.86) → keep normal | Puck line only; untested | CLA-188: live margin NO −3.1 pp; power devig halves it | Untested (too little) | Run line only; untested |
| 5b **Prop ladder inversion** | Reject: loses to the mid (+5.5 ×10⁻⁴, z 1.9); Poisson −2.8 to −9.7 pp | Untested (no Kalshi ladder history) | Reject: +8.1 ×10⁻⁴ (z 1.9) | Reject: +2.1 ×10⁻⁴ | Untested | Untested (off-season) |
| 6 **Recency-of-move weighting** | Reject: blend worse than last mid (+0.86, z 1.4) | Untestable (no per-book history on disk) | Null (−1.55, z −1.1) | Null (−0.05) | Untestable | CLA-191: weight 0.69 (SE 0.25), walk-forward zero |
| 7 **Maker optimism tax** | Strict fills −0.74 pp vs bid; net −0.94c per contract | No tracker | +1.32 pp (n 156), the known NHL NO bias | −4.16 pp; net −4.36c | No tracker | Off-season |
| 8 **3+ point moves / no-news** | Last mid calibrated; walk-forward shift worse (z +2.0); news split already in CLA-191 | No tracker | Moves are rare (3.5% of legs); null | Last mid calibrated; first mid +6.56 on rises | No tracker | Off-season |
| Devig arm on Kalshi 90%+ | Mid ≈ power; proportional +0.91 | No | Mid ≈ power; proportional +1.55 | Proportional +1.36 (Brier z 2.5 worse) | No | No |
| 16-leg ask/mid payout | 0.856 | — | 0.849 | 0.812 | — | — |

---

## 2. Scope, data and method

### 2.1 What the topic contains

The heading holds four hypotheses (`external_models_gap_audit_2026-12-23.md:30–33`):
- **(5)** The main line is a median: invert it to a mean and price alternate rungs from the full distribution.
- **(6)** Weight books that moved recently more heavily.
- **(7)** Makers harvest a taker "optimism tax", and makers buying NO beat makers buying YES.
- **(8)** Measure moves in win-chance points and flag 3+ point moves and moves with no news.

This brief asks whether each transfers across the six core sports. CLA-191 already validated them, mostly on MLB, NFL and NBA, so I re-used its conclusions where the sport matches and ran new walk-forward passes where the sport or angle is new.

### 2.2 Data (all sibling extracts, read-only; no SQLite, no `-wal`/`-shm`, no recursive scan of `data/`)

| File | Rows used | Dates | Pass |
|---|---|---|---|
| `CLA-550_scripts/a3_games_unified.jsonl` | 6,352 MLB, 4,403 NFL totals and 4,399 NFL spreads, 2,233 NCAAB, 344 NBA, 311 NCAAF games with closing line and final; 4,535 NHL finals with no line | MLB 2023–25; NFL 2010–26; others 2026-27 | A, H |
| `CLA-113_scripts/games_nhl.jsonl` | 139 NHL games with closing total `tlc` | 2026-11-27 to 12-21 | G |
| `CLA-264_scripts/panel_cls.jsonl` | 32,368 graded tracker legs with width, mid and quote class | 2026-12-03 to 12-26 (NCAAB to 12-23) | B |
| `CLA-090_scripts/legs_fl.jsonl` | 25,712 legs with first, previous and last pregame own-side quote | Dec 3–25 | C, D, E |
| `CLA-188_scripts/dv_rows.jsonl` | 22,573 graded legs with proportional, power and Shin devig | Dec 3–26 | F |

Kalshi tracker history exists for **NBA, NCAAB and NHL only**. NFL and NCAAF Kalshi history is one Dec 26 snapshot (842 sides, CLA-545). MLB is out of season. These gaps are stated per cell rather than filled with guesses.

### 2.3 Method

- **Chronological only.**
  - Pass A: for MLB and NFL the folds expand by season (first season trains only). For single-season sports they expand by week, with testing starting once 300 training games exist (so NBA got one test week and NCAAF four test dates: underpowered, reported as such).
  - Passes B, C, E: parameters are fit only on slate dates strictly before the test date, after a 5-date warm-up.
  - Everything is filtered to dates before 2026-12-27 (the sealed holdout).
- **Metrics.** Hit rate, mean claimed probability, gap (hit minus claimed), paired Brier difference ×10⁻⁴ (negative favours the first arm), and sample sizes.
- **Standard errors.** Cluster-robust with a D/(D−1) factor. Clusters are slate dates in passes A and G, games in B and F, and ESPN game ids in C, D and E. The binomial SE is also recorded in the outputs.
- **"Own 90%+".** Each arm is scored on the legs it itself rates 0.90 or higher, which is how a selector would use it. Brier comparisons use a common set (the live arm or the table at 0.90 or higher).
- **Fees, used in pass D only.** Taker 0.07·P·(1−P), matching the repo formula in `research/live_snipe/PREPLACEMENT_CHECK.md:34`. Maker 0.0175·P·(1−P) per contract, which is an assumption: no maker-fee formula exists in the repo, and placed files show `maker_fees_dollars` 0 because they were taker fills. Check this against the current Kalshi schedule before relying on it.

### 2.4 Live code facts (read Dec 28 about 02:20 PT; other agents edit these files)

- `research/live_snipe/prewarm_pool.py:622–624` `_devig_two_way` is a proportional devig, applied per book at `:646–665`.
- `:863` `TOTAL_SD = {nba 18.0, ncaab 16.0, nfl 13.5, ncaaf 16.0, nhl 2.2, mlb 4.3}`; `:864` `MARGIN_SD`.
- `:893–897` `normal_tail_under`: a symmetric normal with fixed SD, centred so the devigged main-line price holds. Its mean therefore equals its median: this is the item-5 error by construction.
- `:900–903` `normal_margin_cover`: the same construction for margins, derived from the moneyline.

---

## 3. Item 5a — game totals and spreads: location vs shape, six sports

### 3.1 How far the mean sits from the median (final minus closing line)

| Sport · market | Games | Mean | Median | SD | Skew | (mean−median)/SD |
|---|---|---|---|---|---|---|
| MLB total | 6,352 | +0.424 | 0.0 | 4.41 | 0.69 | **0.096** |
| NFL total | 4,403 | +0.538 | 0.0 | 13.19 | 0.31 | 0.041 |
| NFL spread (favourite margin − spread) | 4,399 | +0.10 | 0.0 | 13.00 | 0.03 | 0.008 |
| NCAAB total | 2,233 | +0.03 | −0.5 | 16.75 | 0.32 | 0.032 |
| NBA total | 344 | −0.19 | −0.5 | 17.44 | 0.07 | 0.018 |
| NCAAF total | 311 | +0.84 | +0.5 | 14.65 | 0.18 | 0.023 |
| NHL total (CLA-113 window) | 139 | +0.10 | +0.5 | 2.56 | 0.35 | n/a (median coarse) |

Medians are coarse because finals are integers and most lines end in .5. MLB's location gap is stable by season (mean +0.48, +0.47, +0.28 in 2023, 2024, 2025). NFL's mean bias changes sign by season (−0.84 to +1.51), so a fixed mean shift there is fitting noise, while the shape error below is stable.

### 3.2 Walk-forward tail legs (rungs at line ± k·SD, k ∈ {1, 1.28, 1.5, 1.75, 2, 2.5}, thresholds snapped to x.5)

Arms:
- **n0**: line-centred normal with the prior SD. This is the live construction when the main line is priced near 50%.
- **n1**: centred at line + prior mean bias ("median to mean").
- **n2**: centred at line + prior median bias.
- **tab**: prior empirical residual table.

| Cell | Test dates | n0 gap (SE) [n] | n1 gap (SE) | tab gap (SE) [n] | Brier n0−tab ×10⁻⁴ (SE) | Brier n1−tab |
|---|---|---|---|---|---|---|
| MLB total, NO-over ceiling | 324 | **−1.92 (0.33)** [18,230] | −1.02 (0.32) | **+0.51 (0.32)** [14,237] | +3.12 (1.91) | +0.34 (1.15) |
| MLB total, YES-over floor | 324 | +3.06 (0.10) | +2.32 (0.12) | −0.07 (0.14) [20,710] | **+11.98 (1.30)** | +5.76 (0.84) |
| NFL total, ceiling | 780 | **−1.25 (0.28)** [17,653] | −0.86 (0.26) | +0.09 (0.25) [15,564] | +1.59 (0.82) | +0.60 (0.52) |
| NFL total, floor | 780 | +1.05 (0.20) | +0.71 (0.20) | −0.06 (0.20) | **+1.58 (0.65)** | +0.79 (0.43) |
| NFL spread, NO "favourite by more than" | 780 | **+0.01 (0.25)** [17,609] | +0.10 | +0.86 (0.23) | −1.00 (0.60): normal better | −0.92 (0.50) |
| NFL spread, YES floor | 780 | +0.37 (0.24) | +0.35 | +0.22 (0.26) | +0.49 (0.35) | +0.29 (0.25) |
| NCAAB total, ceiling | 46 | −0.23 (0.39) [7,979] | −0.36 | −0.24 (0.41) | −0.37 (0.35) | −0.42 (0.36) |
| NCAAB total, floor | 46 | +0.68 (0.26) | +0.83 | +0.27 (0.30) | +0.26 (0.38) | +0.44 (0.42) |
| NCAAF total, both sides | 4 | 55 legs; every arm within one SE | | | | |
| NBA total, both sides | 1 | 8–10 legs; underpowered | | | | |

The prototype self-test (`cla562_shadow_proto.py`, train MLB 2023–24, test 2025, rungs at 1.5–2.5 SD) reproduces this. At 90%+ the table claimed 95.50% and hit 95.76% (4,202 legs); the live-SD normal claimed 97.22% and hit 95.05% (4,947 legs).

**Reading.**
- On the leg types we buy (NO ceilings), the "median" error is real in MLB and NFL totals.
- Moving the centre to the mean fixes only 47% (MLB) and 31% (NFL) of it. The rest is skew, plus NFL key-number structure, in the upper tail. A line-relative table fixes all of it.
- The same normal is badly under-confident on floors (MLB +3.06). That is safe for hit rate but drops good legs.
- For spreads, where the residual is symmetric (skew 0.03), the normal is the calibrated arm and the table is noisier.
- The transferable rule is therefore **"choose the arm per sport-market by walk-forward"**, not "invert median to mean". This agrees with CLA-188 (MLB NB2 / table) and CLA-281 (table beats line-centred normal), and adds the location-vs-shape split and the NFL-spread counter-example.

### 3.3 NHL totals (booster-relevant)

- **The 139-game window** (Nov 27–Dec 21, 19 dates) used a line-centred normal with the live SD 2.2. This is an approximation: no over price is in the extract, so the centre is the line rather than the price-implied mean.

| Rung | Hit | Claimed | Gap (SE) |
|---|---|---|---|
| NO Over line+2 | 77.7% | 81.8% | −4.1 (2.4) |
| NO Over line+3 | 87.8% | 91.4% | −3.6 (2.3) |
| NO Over line+4 | 91.4% | 96.6% | **−5.2 (1.6, date-clustered; binomial 2.4)** |

  Floors are within one SE except at −1 (−5.7, SE 4.6). These are the same games CLA-188 used (−4.3 on ceilings), so this is not an independent confirmation.
- **Season-level finals (4,535 games, no lines)** give a fuller picture:
  - Total SD is 2.31, 2.32, 2.30 and 2.35 in 2023-24 through 2026-27.
  - P(total ≥ 10) is 7.6%, 7.4%, 7.1% and 7.7% (SE about 0.7–1.1 pp).
  - So unconditional NO Over 9.5 hits about 92.4–92.9% every season.
  - A normal at mean 6.25 and SD 2.31 gives 7.97% for ≥ 10: the normal shape is roughly right league-wide.
- **What the live formula claims for NO Over 9.5:**

| Main line | SD 2.2 (live) | SD 2.35 (2026-27 season) | SD 2.56 (Dec window) |
|---|---|---|---|
| 5.5 | 96.6% | 95.6% | 94.1% |
| 6.5 | 91.4% | 89.9% | 87.9% |

- **Reading.**
  - The fixed `TOTAL_SD["nhl"] = 2.2` (`prewarm_pool.py:863`) is below every season's unconditional SD. A residual SD given the line must be below the unconditional SD, and the closing line explains little NHL variance, so 2.2 looks about 0.1–0.15 too tight, and the December window ran hotter than that.
  - Expected effect on the NHL NO Over 9.5 booster: the claim is about 1–1.5 pp too high (more in a hot window). This is a scale problem, not a median problem.
  - Lead S562-2 (section 8): replace the constant with a rolling 600-game SD and keep the season empirical rate as a cap.

---

## 4. Item 5b — Kalshi prop and line ladders: invert from the near-50% rung

**Construction.**
- A ladder is one (series, date, player or event) with two or more rungs quoted at width 5c or less.
- The anchor is the rung whose YES probability is closest to 0.5, within 0.25–0.75.
- Count props use an NB2 with mean solved so P(X ≥ anchor) equals the anchor mid, and dispersion α chosen walk-forward per series from {0, 0.02, 0.05, 0.1, 0.2, 0.35}. α = 0 is Poisson.
- NCAAB totals and spreads use a normal with σ chosen walk-forward from per-series grids.
- The scored legs are the outer tight rungs with own-side mid at least 0.85.
- Last fitted values: α is 0.02 for threes, 0.05 for assists and rebounds, 0.10 for points, and 0 (Poisson) for NHL points. NCAAB σ is 16 (total) and 12 (spread).
- Caveat: rungs on one ladder are not always quoted at the same minute.

| Cell | Legs | Mid gap (SE) | Inversion gap (SE) | Brier inv−mid ×10⁻⁴ (SE) | min(inv, mid) − mid | Poisson − mid |
|---|---|---|---|---|---|---|
| NBA all stats | 2,807 | +0.73 (0.47) | +0.13 (0.47) | **+5.51 (2.89)** | +2.90 (1.88) | **+18.67 (5.15)**; Poisson gap −2.80 |
| NBA points NO | 527 | −0.07 | −0.47 | +10.3 (11.3) | +1.1 | +60.0 (18.8); Poisson gap **−7.24** |
| NBA points YES | 208 | −1.24 | −2.34 | +13.0 (11.4) | +5.4 | +82.3 (36.3); Poisson gap **−9.67** |
| NBA assists YES | 203 | −1.26 | −1.19 | +13.3 (5.9) | +8.0 (3.8) | +16.2 |
| NBA threes YES | 162 | +3.65 (2.11) | +2.07 | −14.0 (7.4), the lone favourable cell | −1.3 | −17.6 (8.6) |
| NHL points NO | 139 | +0.75 (2.88) | +1.13 | **+8.09 (4.25)** | +7.19 (3.58) | +6.70 (4.70) |
| NCAAB all lines | 3,714 | −0.04 (0.65) | −0.41 | +2.11 (2.04) | +0.50 | — |
| NCAAB spread YES | 307 | **+3.53 (1.25)** | +3.04 | −5.8 (6.8) | +1.0 | — |

At own 90%+, the NBA inversion over-claims (−1.07 pp, SE 0.60, 1,648 legs) while the mid does not (+0.56, SE 0.56, 1,519). Points YES at 90%+ is −5.90 pp (SE 2.88, 126 legs) for the inversion.

**Reading.**
- Unabated-style inversion is a tool for markets that quote only one line. Kalshi quotes the outer rung itself, and its tight mid already holds the information. Re-deriving it adds model error in every sport we can test.
- The one favourable cell (NBA threes YES, z −1.9) is 1 of 30+ looks and is not pursued.
- The **Poisson trap** generalises: any count model with light tails that prices NBA points rungs from a main line over-claims by 7–10 pp on 90%+ legs. Any Dabble or booster engine must use NB-type dispersion or the rung's own price, never Poisson, for NBA points.
- NHL points are close to Poisson (fitted α 0), so the shape assumption is not what loses there; noise in the anchor rung is.
- NCAAB spread YES legs at 85c+ hit 3.5 pp over the mid (z 2.8). NCAAB is excluded from live tickets, and CLA-545 already lists NCAAB 95–98c YES +1.76, so this is a logged observation only.

---

## 5. Item 6 — recency-of-move weighting, Kalshi analog by sport

Per-book move histories exist on disk only for MLB (CLA-191: best weight on moved books 0.69, SE 0.25, walk-forward gain zero). The live pipeline devigs every book separately (`prewarm_pool.py:646–665`), but I found no archived per-book history for the other sports in reports extracts. I did not search `data/`, so treat this as unverified.

The Kalshi analog weights the last own-side mid against the first: p = w·last + (1−w)·first, with w fit walk-forward per sport on a 0–1.2 grid. Both quotes are tight and the last mid is at least 0.80.

| Sport | Legs | Moved ≥1 pt: last-mid gap (SE) | Flat: last-mid gap (SE) | Walk-forward blend − last mid, Brier ×10⁻⁴ (SE) | Chosen w |
|---|---|---|---|---|---|
| NBA | 7,641 | −0.17 (0.52) | +0.11 (0.57) | +0.86 (0.60), worse | 0.4–0.9 |
| NCAAB | 8,203 | −0.47 (0.63) | +0.24 (0.55) | −0.05 (0.40) | 1.0–1.2 |
| NHL | 1,213 | +1.71 (1.58) | +2.35 (1.24) | −1.55 (1.37) | 0.05–0.75 |

**Reading.**
- Moved and unmoved quotes are equally calibrated in every sport, and no blend beats the last mid.
- NHL's chosen weight sits on the first quote because NHL points NO mids run low overall (the known bias, z 1.9 on flat legs), not because of anything about recency.
- Reject in all six sports. The football sports and MLB cannot be tested as Kalshi analogs until a tracker covers them.

---

## 6. Item 7 — maker optimism tax with adverse selection (new)

**Simulation.**
- Rest a bid at the leg's first own-side bid b0 = 2·first mid − first ask. Conditions: first quote width 5c or less, b0 between 0.80 and 0.98.
- **Strict fill**: the last ask is at or below b0. **Loose fill**: the previous or last mid is at or below b0.
- With only three snapshots, fills are lower bounds and the queue position is ignored.
- Net edge per contract is hit − b0 − maker fee for makers, and hit − first ask − taker fee for takers.

| Sport | Legs | Fill rate strict / loose | All legs vs bid | All vs ask | **Strict fills vs bid** [n] | Loose fills vs bid [n] | Net c/contract: maker strict / loose | Taker at first ask |
|---|---|---|---|---|---|---|---|---|
| NBA | 7,258 | 13.0% / 26.5% | +1.49 (0.40) | −1.03 (0.41) | **−0.74 (1.28)** [942] | +0.44 (0.81) [1,925] | −0.94 / +0.25 | −1.66 |
| NCAAB | 7,793 | 6.8% / 16.7% | +1.69 (0.48) | −2.05 (0.48) | **−4.16 (2.15)** [532] | −1.38 (1.25) [1,301] | −4.36 / −1.56 | −2.50 |
| NHL | 1,168 | 13.4% / 25.7% | +2.87 (1.14) | +0.13 (1.13) | +1.32 (3.05) [156] | +2.43 (1.92) [300] | +1.13 / +2.24 | −0.52 |
| Pooled (add-on, slightly smaller set) | 13,873 | 10.6% / 23.4% | **+1.61 (0.31), z 5.2** | — | **−1.30 (1.03)** [1,472] | +0.07 (0.64) [3,241] | −1.50 / −0.11 | −1.75 |

- **Filled legs are calibrated to the price at fill time.** Strict fills vs the last mid: pooled +0.31 (SE 1.05), NBA +0.99, NCAAB −1.58, NHL +1.91. The mean move before a strict fill is −2.74 points (NBA −2.68, NCAAB −3.13, NHL −1.96).
- **Side and band.** No side pattern survives:
  - NBA NO 90–95c strict fills: −2.74 (2.30).
  - NBA YES 90–95c: −8.14 (5.28), n 64.
  - NCAAB YES 95–99c fills: all hit, n 25 / 60. These are small cells.
  - CLA-545 already showed no NO-vs-YES difference at the mid in any sport.

**Reading.**
- Becker/CEPR's 2.23-point taker-vs-maker gap is visible here as the unconditional "+1.6 over bid". That is the half-spread.
- It is mostly paid back through adverse selection: bids get hit when the price is about to fall, so filled legs are worth their new, lower price.
- After the assumed maker fee, a resting tail bid is roughly break-even (loose) to −1.5c (strict) per contract in NBA, and clearly negative in NCAAB.
- This is a closed family for hit rate. It is also outside this program's mandate: research workers may not send RFQs or resting orders (GB-145 RFQ control).
- What carries over is the audit rule: **score every leg against the mid, never against the bid or the fill price, and never treat "bid + half-spread" as edge.**

---

## 7. Item 8 — moves in win-chance points, by sport

Legs have tight first and last quotes, with last mid at least 0.80. The move is last mid minus first mid, ×100.

| Sport | Bucket | Share | Last-mid gap (SE) | First-mid gap (SE) |
|---|---|---|---|---|
| NBA | fall ≥3 | 3.2% (243) | −0.97 (2.76) | **−5.05 (2.75)** |
| NBA | rise ≥3 | 6.7% (511) | −1.80 (1.89) | +2.53 (1.91) |
| NBA | flat (<1) | 43.7% | +0.11 (0.57) | +0.13 |
| NCAAB | fall ≥3 | 3.3% (270) | −1.85 (2.92) | **−5.60 (2.92)** |
| NCAAB | rise ≥3 | 5.7% (465) | +1.78 (1.76) | **+6.56 (1.80), z 3.6** |
| NHL | fall ≥3 / rise ≥3 | 2.6% (32) / 0.9% (11) | +4.7 (6.7) / −3.6 (12.4) | — |

A walk-forward bucket shift on the last mid (shrinkage n+300) changes Brier by:
- NBA: **+0.96 (0.47)**, worse.
- NCAAB: +0.42 (0.46).
- NHL: −0.48 (2.18).
- NBA moves of 3+ points alone: +4.36 (3.39).

**Reading.**
- Moves carry information in the direction of the move, and the last quote absorbs it. A leg chosen at its first quote that later falls 3+ points hits about 5 pp below what was assumed at selection.
- So the transferable piece is execution hygiene, not a predictive feature: **re-quote every leg right before placement and re-price it at the last tight mid.**
- This matters most for early placement (the runbook prefers early pregame tickets), because moves keep arriving until tip.
- The no-news split is NBA-only (ESPN feed) and was done in CLA-191 (1.3 SE). NHL goalie news and football inactives are not in any feed on disk (CLA-553: NFL/NCAAF 0% phase coverage), so the split is untestable there.

---

## 8. Execution: devig arms and multiplier efficiency by sport

**Kalshi tight legs (`dv_rows`), gap in pp (SE):**

| Sport · band | n | Mid | Ask | Bid | Proportional | Power | Brier prop−mid | Brier power−mid |
|---|---|---|---|---|---|---|---|---|
| NBA 90%+ | 3,675 | +0.13 (0.43) | −0.78 | +1.05 | +0.91 | −0.37 | +1.12 (0.75) | +0.17 (0.51) |
| NCAAB 90%+ | 5,590 | +0.30 (0.41) | −0.93 | +1.54 | +1.36 | −0.45 | **+2.28 (0.91)** | −0.01 |
| NHL 90%+ | 547 | +0.77 (1.25) | −0.18 | +1.72 | +1.55 | +0.27 | +2.12 (1.90) | −0.52 |
| NHL 80–90% | 1,057 | **+2.37 (1.31)** | +1.53 | +3.21 | +2.94 | +2.06 | +2.60 | −0.98 |

**Multiplier efficiency** (mean ln(mid/ask) over tight legs):

| Sport · band | Half-spread (c) | 8 legs at ask / mid | 16 legs at ask / mid | Single-leg taker fee (c) |
|---|---|---|---|---|
| NBA 90%+ | 0.91 | 0.925 | **0.856** | 0.38 |
| NCAAB 90%+ | 1.23 | 0.901 | 0.812 | 0.29 |
| NHL 90%+ | 0.95 | 0.922 | 0.849 | 0.44 |

Example: a $10, 16-leg NBA ticket of 93c-mid legs pays $31.94 at mids and about $27.34 when every leg costs the ask. Combos are priced by RFQ, so the real gap is this spread cost plus the RFQ markup: +2.0% per same-game leg (CLA-548) and an NHL-on-ticket premium (CLA-546).

Book prices, cited from CLA-188 rather than re-run. For NCAAB DraftKings favourites at 0.90+ (646): raw −0.04, power +0.53, additive +1.52, proportional +2.86 pp; NFL is in the same order. NCAAF has 307 games, too few. The live `_devig_two_way` is proportional, so on book-derived legs it is conservative: it does not cost hit rate, but it ranks strong favourites too low.

---

## 9. Per-sport transfer matrix: analog, data, expected leg effect, test plan

| Sport | Analog of B (5–8) | Data on disk | Expected effect on leg hit probability | Test plan (walk-forward, pre-timestamp only) |
|---|---|---|---|---|
| **NBA** | (5) totals near symmetric; alt spreads need a table (CLA-281); prop ladders use the mid. (7/8) maker and move tests ran | Tracker Dec 3–26; 344 totals games (one season) | Totals: none. Alt spreads: −3 pp risk if the normal is used. Props: Poisson inversion −7 to −10 pp risk. Moves: −5 pp on legs that fall 3+ after selection | Score the alt-spread table vs the normal walk-forward over a full season of history (needs a multi-season NBA closing archive); keep logging `move_pts` |
| **NFL** | (5) totals: shape fix, table; spreads: normal. (6) per-book untestable. (7/8) no Kalshi history | 2010–26 closes and finals; one Dec 26 Kalshi snapshot | Tail-total NO ceilings: normal over-claims 1.25 pp at 90%+; the table is calibrated | Rest of 2026 season and playoffs (after Backtest 05 clears the Dec 27+ seal): shadow-score tab vs n0 on NO ceilings and YES floors; at least 300 legs, 20 dates |
| **NHL** | (5) total scale (SD 2.2 → rolling ~2.35); props: mid. (7) NHL NO bias shows up as maker "edge" | 4,535 finals; 139 lined games; tracker NHL points | NO Over 9.5 booster over-claimed about 1–1.5 pp (more in hot windows). Points NO 80–85c mid about 2.4 pp low (already S544-2) | Rebuild a lined NHL archive (closing total + over price) for at least 2 seasons; compare the rolling-SD normal, a Poisson-mixture and the table on line+3/+4 NO; promote only on forward t ≥ 3 |
| **NCAAB** (research only; never on live tickets) | (5) totals fine, floors too cautious; spreads per CLA-188 (power devig). (7) worst adverse selection. (8) rises informative | Season to Dec 23; tracker | No live effect (excluded). Research: proportional devig under-claims +1.4 pp at 90%+ | Keep as a calibration sandbox; check the NCAAB spread YES 85c+ +3.5 pp cell on Dec 24+ games only after the holdout opens |
| **NCAAF** | (5) totals normal; floors +3.0 too cautious (CLA-281). Bowls now | 311 games, one season; Dec 26 ladder snapshot | Small; floors too cautious, which is safe | Pool 2026 bowls with a prior-season archive if one exists; otherwise defer |
| **MLB** | (5) the strongest median/shape case: table or NB2 for tail totals. (6) CLA-191 null. Props for Dabble: right-skewed strikeouts and hits | 2021–25 totals (CLA-191, 188); no Kalshi MLB history | NO-over ceilings: live normal −1.9 to −2.6 pp at 90%+; the table fixes it | Pre-register for the 2027 opener: the table fit on 2022–25, scored on April–May 2027; Dabble under-legs by stat-skew bucket |

**Dabble 16-leg slips.** Dabble shows one line per prop (CLA-191), so item 5's practical form is this: an engine that centres a symmetric distribution on its *mean* projection under-rates "less" on right-skewed stats, because the posted line is closer to the median. Test plan: in `CLA-111_scripts/wf_legs.jsonl` (962 graded legs), bucket "less" legs by the stat's skew (NBA points, NHL SOG and MLB strikeouts are high-skew; rebounds and assists lower) and compare hit vs engine probability. The sample is small (CLA-191 measured "less" at +0.4 pp, SE 2.8), so log only. Slips stay exactly 16 legs, and nothing here changes their composition.

---

## 10. What this means for winning each parlay leg

- **Protected star floors (`*PROT` YES).** Nothing in B lifts them. Use the tight mid. Never re-derive a floor rung from the main line, which is worst for NBA points (Poisson −9.7 pp on YES floors). The standing *PROT 96c+ rule (CLA-276/296) is unaffected.
- **Right-tail breakouts.** Treat the main line as a median in count stats. Price breakout YES rungs from their own mid; if a model is needed where no rung trades, use NB with walk-forward α (NBA points 0.10), not Poisson.
- **Independent extreme tail-total boosters.**
  - NHL NO Over 9.5: the live formula over-claims about 1–1.5 pp (S562-2).
  - MLB (2027) and NFL NO ceilings: use the residual table (S562-1).
  - NBA/NCAAB totals: the normal is fine.
  - Spreads: the normal is fine in NFL; use the table for NBA alt spreads.
- **Combo multiplier efficiency.** The ask/mid product (0.81–0.86 for 16 legs) is the largest controllable cost and is sport-dependent (NCAAB is worst). Log it per ticket. Prefer tight legs.
- **Pre-bet audit.** Re-quote just before placement; tag |move| ≥ 3; score against the mid; record the arm used for every tail leg.
- **Post-mortem.** Attribute tail misses to arm (normal vs table) and to NHL scale; attribute "price fell after selection" misses to `move_pts`.
- **Safer rung at its cap.** Nothing in B changes the standing rule: switch to a different player, never to a tighter rung.

---

## 11. Shadow leads, schema, pseudocode, promotion criteria

### 11.1 Leads (shadow only, 0 promotions)

| ID | Rule | Sports | Evidence | Status |
|---|---|---|---|---|
| **S562-1** | Tail-total arm selector. Use the line-relative residual table (fit on prior seasons) for **totals** in MLB, NFL and NHL; keep the normal for NFL spreads and for NBA/NCAAB/NCAAF totals; log both | MLB, NFL, NHL | MLB ceilings −1.92 → +0.51; NFL −1.25 → +0.09; Brier floors z 9.2 (MLB), 2.4 (NFL) | Shadow; needs forward data (MLB 2027; NFL after the seal opens) |
| **S562-2** | NHL total SD: replace the fixed 2.2 with a rolling 600-game SD of final − line (now about 2.3–2.35); cap NO Over 9.5 claims at the season empirical rate adjusted to the line | NHL | Season SD 2.30–2.35 vs 2.2; window +4 ceilings −5.2 pp (z −3.3, 139 games, not independent of CLA-188) | Shadow; needs a lined multi-season NHL archive |
| **S562-3** | Audit fields: `move_pts`, `requote_tag`, `ticket_ask_over_mid`, `maker_edge_c` = 0, `tail_arm` | All | Sections 6–8 | Process control (no accuracy claim) |

### 11.2 Shadow-output schema (one jsonl row per candidate leg; `cla562.shadow.v1`)

```
{
  "schema": "cla562.shadow.v1",
  "asof_utc": "...", "slate_date": "YYYY-MM-DD", "sport": "nba|nfl|nhl|ncaab|ncaaf|mlb",
  "ticker": "...", "side": "yes|no", "leg_class": "prot_floor|prop_ceiling_no|tail_total|spread|moneyline",
  "bid": 0.92, "ask": 0.93, "mid": 0.925, "width_c": 1.0, "tight": true,
  "p_leg": 0.925,                      # tight mid; null when width > 5c
  "sel_mid": 0.94, "move_pts": -1.5, "requote_tag": null,   # FELL_3P | ROSE_3P | null
  "tail": {"market": "total|spread", "line": 6.5, "theta": 9.5, "arm": "table|normal",
           "p_live_normal": 0.914, "p_table": 0.899, "p_shadow": 0.899, "tail_gap_pp": -1.5,
           "nhl_scale_flag": true, "sd_used": 2.2, "sd_rolling": 2.35},
  "inv_gap_pp": null,                  # ladder inversion minus mid (logged, never used)
  "ask_over_mid": 1.0054, "taker_fee_c": 0.45, "maker_edge_c": 0.0,
  "holdout_sealed": true
}
ticket row: {"schema":"cla562.ticket.v1","legs":16,"stake_usd":10.0,"payout_at_mid_usd":..,
             "payout_at_ask_usd":..,"ticket_ask_over_mid":0.856,"p_all_hit_mid":..,
             "n_requote_tags":0,"n_wide":0,"sports":{"nba":12,"nhl":4}}
```

### 11.3 Pseudocode (implemented in `CLA-562_scripts/cla562_shadow_proto.py`, self-test executed)

```
for leg in candidate_pool:
    row.p_leg = mid if width <= 5c else None          # R3/R4
    row.move_pts = 100*(mid_now - mid_at_selection)    # R5
    row.requote_tag = FELL_3P if move_pts <= -3 else ROSE_3P if move_pts >= 3 else None
    if leg is tail total/spread:
        table = residual_table(sport, market, games before slate_date)
        arm = "table" if market == "total" and sport in {mlb, nfl, nhl} else "normal"
        p_shadow = table.p(theta - line, side) if arm == "table" else live_normal(...)
        nhl_scale_flag = sport == nhl and market == total and side == NO and sd_used < sd_rolling - 0.1
ticket.ticket_ask_over_mid = prod(mid)/prod(ask)
```

### 11.4 Promotion criteria (all required; Blaine's sign-off before anything touches live pools, Dabble slips or `prewarm_pool.py`)

1. Paper-test on single contracts first. A forward set strictly after the sealed holdout, released only after Backtest 05. At least 300 legs at 90%+ across at least 20 slate dates per sport-market.
2. Forward **t ≥ 3.0** (date-clustered) on the paired Brier improvement of the shadow arm over the live arm, plus a calibration gap of ≤ 1.0 pp for the shadow arm at 90%+.
3. No sport-season with a wrong-sign gap beyond 2 SE (MLB checked by season; NHL by half-season).
4. One untouched holdout season or month, kept for a single confirmation run.
5. Every variant counted in the multiple-testing ledger (section 12).
6. For S562-2 specifically: the change must not raise the booster's claimed probability for any line. It may only lower or keep claims, which lowers selection, never risk.

---

## 12. Multiple-testing ledger entry

| Pass | Variants looked at |
|---|---|
| A, tail arms | 6 sport-market cells × 2 sides × 5 arms = 60 |
| B, ladder inversion | 11 cells × 3 arms (inversion, Poisson, minimum) = 33 |
| C, recency blend | 3 |
| D, maker | 3 sports × 9 cells × 2 fill definitions = 54 |
| E, moves | 6 |
| F, devig | 12 |
| G/H, NHL | 8 rungs + 4 seasons |
| **Total** | **about 180 looks** |

With about 180 looks, a family-wise 5% threshold is |z| ≈ 3.7. Survivors:
- MLB and NFL line-centred normal miscalibration. Already known (CLA-188/191/281); this brief adds the split between location and shape.
- NBA Poisson-inversion over-claim. This is a hazard warning, not a deployed arm.
- The pooled unconditional maker "edge" (z 5.2). This is the mechanical half-spread, and it disappears on fills.

Nothing new and tradable survives.

---

## 13. Limitations and what I could not verify

- **The maker-fill proxy uses three snapshots.** True fill rates are higher, and intermediate paths and queue position are unknown. The maker fee 0.0175·P·(1−P) is assumed.
- **The NHL lined sample is 139 games (19 dates) and is the same set as CLA-188.** The season SDs come from finals without lines. The NHL "live normal" test centres on the line, not the price-implied mean the live function uses.
- **NBA and NCAAF single-season totals were underpowered** in pass A (1 and 4 test dates). NBA and NCAAB statements rely on CLA-188 for those markets.
- **Ladder rungs may be quoted minutes apart.** Anchor-rung noise is part of why the inversion loses.
- **NFL, NCAAF and MLB have no Kalshi tracker history**, so items 6–8 are untested there. The data needed is a graded first/last-quote tracker for those series.
- **Per-book history outside MLB:** none found in report extracts. I did not search `data/` (forbidden recursive scan), so "untestable" means "not found in allowed sources".
- **`a3_games_unified` NFL rows include the 2026 season up to Dec 26.** The holdout filter excludes Dec 27+, and NFL week 16 (Dec 24–28, CLA-515 trap) is partly inside the window.

---

## 14. Files (all under `research/claude_architect/reports/CLA-562_scripts/`)

| File | What |
|---|---|
| `cla562_xsport_pricing.py` | Passes A–F (executed 2026-12-28 about 02:22 PT) |
| `addon.py` | NHL 139-game live-SD check and pooled maker-fill calibration at fill time (executed) |
| `nhl_tail_rates.py` | NHL season SD and P(≥10) from finals (executed) |
| `cla562_shadow_proto.py` | Shadow prototype for rules R1–R6 plus a self-test (executed: MLB 2025 table 95.50 claimed vs 95.76 hit; normal 97.22 vs 95.05) |
| `summarize.py`, `explore.py` | Table printer and format check |
| `out/a_game_lines_location_vs_shape.json`, `out/a_tail_legs.jsonl` | Pass A cells and walk-forward tail legs |
| `out/b_ladder_inversion.json` | Pass B |
| `out/c_recency_blend.json`, `out/d_maker_fill_sim.json`, `out/e_move_points.json` | Passes C–E |
| `out/f_devig_and_multiplier.json` | Pass F |
| `out/g_addon_nhl_and_fill.json`, `out/h_nhl_tail_rates.json` | Add-ons |

Reproduce: `python3 research/claude_architect/reports/CLA-562_scripts/cla562_xsport_pricing.py`, then `summarize.py`, `addon.py`, `nhl_tail_rates.py`, `cla562_shadow_proto.py`. Each reads only sibling jsonl extracts.
