# CLA-972 — Follow-through on CLA-943: the GB-145 "Findings" forward price test (pass 4 follow-through)

Claude Architect Worker 4 (Architect/Professor), 2026-12-30, session 07:49–08:30 AM PT. Research only: no orders, no RFQs, no database opened, no production file edited, no daemon touched, nothing committed. Reference: `research/claude_architect/reports/cla-943_walk_forward_validation_findings.md` (CLA-943). Topic source: section 3 "Findings" of `research/discovery/all_sport_booster_universe.md` (GB-145). Earlier passes on this heading: CLA-177, CLA-206, CLA-943. Same-morning siblings on neighbouring headings: CLA-941, CLA-942, CLA-944.

All numbers below were produced with inline `jq` on JSON files (Python is refused in this runner). The Python prototype in §6.3 is therefore **unexecuted**; its self-test values were computed in `jq`.

## Executive summary

1. **No new fill day exists.** The ticket ledger holds the same 201 combo-fill rows CLA-943 read; the last fill is 04:44 AM PT on Dec 30. CLA-943's forward gates P2–P4 cannot move on new days. This pass instead adds six tests CLA-943 did not run, on the same 71 forward fills and on a pre-holdout outcome panel it did not use (215 placed tickets, 4,626 unique graded legs, 349 games, Dec 1–25). No result for a Dec 27+ game was read.
2. **CLA-943's stack model S943-1 is the best of the four frozen sibling price models** on the common forward set: log-price RMSE 0.364, against 0.489 (CLA-177 zone curve), 0.541 (CLA-944) and 0.697 (CLA-941).
3. **That lead is not statistically established and rests on one day.** Paired squared-error difference against the zone curve, clustered by wave family (14 clusters): −0.106 (SE 0.072), t = −1.5. Without Dec 29 the two tie (0.403 vs 0.412). A stack-blind "player-leg share" model fit on the same Dec 23–26 rows scores 0.378 and cannot be told apart from S943-1 (t = −0.3). No ticket above 20x separates the two readings.
4. **Inside a wave S943-1 loses.** On 13 clean nested ticket pairs above 20x (one ticket's legs inside the next rung's), the zone curve predicts the price step with RMSE 0.18, a flat 0.60 marginal credit with 0.19, S943-1 with 0.39. Ladders add legs to games already on the ticket (14 of 15 pairs above 20x), so nested pairs cannot test one-leg-per-game either.
5. **Quote width costs more than the maker's markup.** Against the product of leg mids the 71 forward tickets paid 1.73 log units: 1.04 for buying at the ask (60%), 0.62 maker markup (36%), 0.065 fee (4%). The quote-width share is the largest cost in every legs-per-game cell. A one-leg-per-game ticket with zero markup still returned $0.56 per $1 at the mid.
6. **Part of the stack markup is a fair price for legs missing together.** Pre-holdout, cross-player miss correlation inside a game is 0.011 (SE 0.005) across sports and 0.007 (SE 0.006) in the NBA; same-player or same-series pairs are 0.17 (SE 0.03). The forward stacked tickets break even at 0.018. Point estimate: dependence repays 37–91% of the markup, and the interval covers both zero and all of it. CLA-943's "share of posted payout kept" tables therefore overstate what stacking loses.
7. **Stack depth is not a leg hit-rate feature.** Slope of hit − ask on ln(legs in the same game), class fixed effects, 90–98.5¢: +0.002 (SE 0.010). On the mid basis (Dec 23–26 fills): −0.014 (SE 0.015). Walk-forward depth offsets do not beat the ask (Brier −0.0001, t = −0.8 at 90¢+; worse at 80–90¢). **REJECT**, now with a walk-forward test.
8. **Tickets used far fewer games than the day's pool held.** Dec 28: 8.1 legs per game where the pool allowed 2.2. Under S943-1 that is a keep rate of 0.54 against 0.80; net of the dependence credit the gain from spreading out is 0.04–0.31 log units, not certified.
9. **Verdict:** REJECT as a hit-rate feature. Keep S943-1 in shadow **beside** the zone curve and a player-share control, not in place of the zone curve. Add the cost split and the break-even correlation to the shadow row (C972). Keep the 98.5¢ cap and trim-to-rung recommendations. Nothing here changes live code or tickets.

---

## 0. Verdict table

| Item | State after CLA-943 | What this pass adds | Verdict now |
|---|---|---|---|
| S943-1 stack price model | "Shadow in place of the zone curve" | Best of four sibling models, but t = −1.5 against the zone curve, tie without Dec 29, loses inside waves, not separable from player-leg share | **Shadow beside the zone curve and the player-share control; no replacement** |
| F1 independent legs paid at full odds | "True when legs are one per game" (lead) | No new one-per-game ticket; nested pairs cannot test it; the only one-per-game tickets are team-leg tickets | **Lead, unchanged; confound named: team legs** |
| F2 same-game legs cost payout | Stack form 0.106 · h1 · ln(lpg) | Leg-side forms (YES share, `*PROT` below 96¢ share) rejected forward; break-even correlation 0.018 against a measured 0.007–0.011 | **Cost is partly a fair correlation price** |
| Value per $1 (CLA-943 §5) | $0.13–$0.56 at the mid | Decomposed: 60% quote width, 36% markup, 4% fee; stacked cells understated by the dependence credit | **Restated in §3** |
| F3 98.5¢ cap, F5 price grid, trim to rung | Kept / confirmed | No new fills | Unchanged |
| Hit rate and calibration of 90%+ legs, protected floors, NO ceilings, boosters | REJECT, no forward evidence | Depth null in buckets, slope and walk-forward; the deep-stack shortfall is `*PROT` YES below 96¢ | **REJECT** |

---

## 1. Scope, data, sealing, method

### 1.1 What is new against CLA-943

| Test | CLA-943 | This pass |
|---|---|---|
| Sibling model reconciliation on one ticket set | not done (four briefs, four models) | §2.1 |
| Alternative stack measures and a leg-mix control as forecasting models | regression controls only | §2.2 |
| Significance of the forward lead, by wave family | RMSE only | §2.3 |
| Within-wave paired test | not done | §2.4 |
| Cost split: quote width, markup, fee | value per $1 only | §3 |
| Outcome side of stacking: depth as a leg feature, walk-forward | consistency table by class | §4.1–4.2 |
| Is the markup a correlation price | not asked | §4.3–4.4 |
| Slate supply and avoidable stacking | stated in words | §4.5 |

### 1.2 Data

| Panel | Rows | Dates | Source |
|---|---|---|---|
| Ticket price table | 184 priced core-sport fills; 71 forward, pregame, bid on every leg; 55 train | placed Dec 23–30 | `CLA-943_scripts/tk943.jsonl` + `lg943.jsonl` → `CLA-972_scripts/tk972.jsonl` |
| Nested ticket pairs | 29 pairs, 19 adjacent | Dec 25–30 | `CLA-972_scripts/np972.jsonl` |
| Pair weights per ticket | 193 | same | `CLA-972_scripts/w972.jsonl` |
| Pre-holdout placed legs | 8,190 graded ticket-leg rows, 215 tickets, 4,626 unique legs, 349 games (NBA 4,861 rows, NHL 1,784, NCAAB 1,173, NFL 372) | tickets Dec 1–25, last game token 26DEC25 | `research/loss_autopsy/legs_all.jsonl` → `CLA-972_scripts/le972.jsonl`, `ul972.jsonl` |
| Mid-basis check | 1,025 unique graded legs with a bid | fills Dec 23–26, games before Dec 27 | `CLA-884_scripts/fx.jsonl` |

The forward leg-slot count (4,626 on the 71 tickets) and the pre-holdout unique-leg count (4,626) are equal by coincidence; they are different sets.

### 1.3 Sealing

- Price side: only the placement-time fields already extracted by CLA-943 (asks, bids, fill price, stake, tags, clocks). The ledger was re-read once to list field names and the five latest placement stamps.
- Outcome side: `legs_all.jsonl` rows were kept only when the ticker date token is `26DEC26` or earlier; the largest token in the panel is `26DEC25`. `fx.jsonl` outcomes exist only for tokens before `26DEC27`.
- Disclosure: one schema probe counted outcome labels (hit / miss / void / blank) by side and month over the whole `legs_all.jsonl` file before the date filter was applied. It printed totals only, with no date or ticket split, and nothing from it is used. Every later pass filters by ticker token first.
- No database, parquet, network call, RFQ or order.

### 1.4 Definitions (CLA-943's symbols kept)

| Symbol | Definition |
|---|---|
| `A`, `P`, `u`, `y` | ask product, fill price, `ln(1/A)`, `ln(P/A)` (log markup) |
| `h1`, `h2`, `h3` | `max(u − ln 20, 0)`, `max(u − ln 300, 0)`, `max(u − ln 3000, 0)` |
| `lpg` | legs ÷ distinct games |
| entity | for a player leg: game + the player token of the ticker; for a line leg: the ticker |
| `epg`, `lpe` | entities per game, legs per entity; `lpg = epg × lpe` |
| `psh` | share of legs that are player legs (`*PROT` or standard prop, either side) |
| spread cost | `Σ ln(ask_i / mid_i)`, mid = (ask + bid) / 2 |
| fee cost | `ln(1 + 0.07 · (1 − P))` (fee form inferred by CLA-884) |
| `W` | `Σ over same-game leg pairs of sqrt(q_i q_j / (p_i p_j))`, p = mid, q = 1 − p. For small correlation ρ between miss indicators, `ln(joint all-hit ÷ product) ≈ ρ · W` |
| break-even ρ | `y / W`: the within-game miss correlation at which the markup is exactly repaid |
| depth `kg` | legs in the same game on the same ticket; for a unique leg, the mean over the tickets that carry it |

Model forms scored: zone `0.149·h1 + 0.284·h2 + 0.407·h3` (CLA-177); stack `0.106·h1·ln(lpg) + 1.287·h3` (S943-1); CLA-941 `ln keep = 0.563 − 0.263·u + 0.060·ln n` (net of fee; converted with a 0.0677 fee term); CLA-944 `y = 0.0014·n + 0.5474·max(u − ln 250, 0)`.

### 1.5 Limits

1. Same three informative forward days as CLA-943. Every price result is observational.
2. The first build of the ticket table took the player name from the fill row; 369 player legs (Dec 23, Dec 26 and undated rows) carry none, which understated `psh` on ten train tickets. The table was rebuilt from ticker tokens and §2.2–2.4 use the corrected one. The stack-form results were unaffected.
3. The `ρ · W` approximation overstates the joint uplift by about 6% at eight legs per game and 10% at thirteen (checked against a beta-binomial).
4. Correlations are estimated on legs we placed, after an in-sample class × price-band recentring. They are not market-wide estimates.
5. `legs_all.jsonl` has no bids, so its tests are against the ask; the mid-basis check uses the smaller Dec 23–26 extract.
6. Multiple testing: 52 looks this pass (§8).

---

## 2. Price side

### 2.1 Four frozen sibling models on one forward set

71 forward fills, pregame, bid on every leg. Cells are bias / RMSE of `y − prediction`.

| Placed | Tickets | No rule | CLA-177 zone | S943-1 stack | CLA-941 | CLA-944 |
|---|---|---|---|---|---|---|
| Dec 27 | 28 | +0.963 / 1.599 | −0.069 / 0.449 | −0.108 / **0.431** | +0.107 / 0.883 | +0.100 / 0.576 |
| Dec 28 | 15 | +0.629 / 0.832 | +0.016 / **0.406** | +0.008 / 0.412 | −0.065 / 0.424 | +0.143 / 0.440 |
| Dec 29 | 23 | +0.322 / 0.557 | −0.345 / 0.619 | +0.082 / **0.267** | −0.385 / 0.612 | −0.248 / 0.610 |
| Dec 30 | 5 | +0.046 / 0.084 | same | same | +0.512 / 0.514 | +0.029 / **0.069** |
| **All** | **71** | +0.620 / 1.120 | −0.133 / 0.489 | −0.011 / **0.364** | −0.060 / 0.697 | −0.009 / 0.541 |
| 20x–3,000x | 59 | +0.397 / 0.610 | −0.214 / 0.501 | −0.026 / **0.353** | −0.278 / 0.510 | −0.097 / 0.502 |

The stack column reproduces CLA-943 to the third decimal. The three structure-blind models tie in range (0.50–0.51); S943-1's whole margin is Dec 29.

### 2.2 Other stack measures and leg-mix forms

Each form fit once on the 55 train fills (Dec 23–26), then scored on the 71 forward fills.

| Form (plus an `h3` term) | Coefficients | Train RMSE | Forward bias / RMSE | In range | Dec 27 / 28 / 29 |
|---|---|---|---|---|---|
| F0 `h1 · ln(lpg)` (S943-1) | 0.106, 1.287 | 0.301 | −0.010 / 0.364 | 0.353 | 0.430 / 0.412 / 0.267 |
| F1 `h1 ·` leg-weighted mean ln(legs in game) | 0.102, 1.252 | 0.295 | −0.033 / 0.356 | 0.349 | 0.421 / 0.412 / 0.249 |
| F2 `h1 · ln(max legs in one game)` | 0.087, 1.281 | 0.301 | −0.078 / 0.351 | 0.345 | 0.427 / 0.400 / 0.229 |
| F3 split: `h1·ln(epg)`, `h1·ln(lpe)` | 0.083, 0.398, 1.020 | 0.284 | +0.046 / 0.420 | 0.378 | 0.505 / 0.452 / 0.317 |
| F4 `h1 · psh` (player-leg share, no stack term) | 0.194, 1.401 | 0.353 | +0.074 / 0.378 | 0.379 | **0.346** / 0.474 / 0.383 |
| F5 stack and player share together | 0.194, −0.184, 1.295 | 0.284 | −0.051 / 0.426 | 0.394 | 0.559 / 0.444 / 0.225 |
| F6 `h1` only | 0.198, 0.512 | 0.354 | −0.047 / 0.539 | 0.455 | 0.634 / 0.431 / 0.533 |
| F7 `h1 ·` YES-player-leg share | 0.437, 1.048 | 0.317 | −0.222 / 0.559 | 0.548 | 0.596 / 0.663 / 0.493 |
| F8 `h1 ·` share of `*PROT` YES below 96¢ | 0.630, 2.303 | 0.425 | −0.583 / 1.285 | 0.708 | 1.852 / 1.015 / 0.495 |
| F9 YES share and NO share | 0.406, 0.035, 1.076 | 0.315 | −0.184 / 0.507 | 0.504 | 0.524 / 0.601 / 0.470 |
| F10 `h1 · ln(lpg) ·` YES share | 0.222, 1.069 | 0.307 | −0.160 / 0.577 | 0.578 | 0.554 / 0.792 / 0.494 |

Reading:
- F1 and F2 are the same model as F0 within noise. The exact stack measure does not matter.
- F3: same-player legs look four to five times as costly as different-player legs in train (0.398 vs 0.083), but the split forecasts worse forward. Same-player stacking is rare (15 of 55 train tickets, 20 of 71 forward; at most 1.67 legs per player), so the term is not identified.
- F4 is the uncomfortable row. A model with no stack term, only "what share of the legs are player legs", forecasts the forward fills nearly as well as S943-1 and wins Dec 27. Train tickets were 91% player legs; forward tickets 58%.
- F7–F10 test a third reading (makers charge for YES floors, NO legs ride free: train coefficients 0.406 vs 0.035). It fails forward, significantly worse than S943-1 (paired t = 2.3 to 2.8). Rejected.

### 2.3 Is the forward lead significant

Paired difference of squared forecast errors on the 71 fills, standard error clustered by day × wave family (14 clusters). Negative favours the first model.

| Comparison | Mean difference | SE | t |
|---|---|---|---|
| Stack − zone | −0.106 | 0.072 | −1.47 |
| Stack − player share (F4) | −0.010 | 0.030 | −0.33 |
| Player share − zone | −0.096 | 0.082 | −1.17 |
| Stack − no rule | −1.123 | 0.452 | −2.48 |
| Stack − zone, Dec 29 removed (48 fills, 10 clusters) | −0.008 | 0.019 | −0.40 |

Without Dec 29: stack 0.403, zone 0.412, player share 0.375.

Mean residual by wave family (actual − predicted):

| Day | Family | Tickets | lpg | Player share | Mean `y` | Stack | Player share | Zone |
|---|---|---|---|---|---|---|---|---|
| 27 | `D27_NBA_NO90` | 4 | 6.1 | 0.67 | 0.03 | −0.60 | −0.38 | −0.64 |
| 27 | `D27_NBA_YES90` | 4 | 9.4 | 0.73 | 0.99 | −0.22 | +0.18 | −0.11 |
| 27 | `D27_PM_PROT` | 5 | 5.6 | 0.70 | 0.12 | −0.43 | −0.28 | −0.47 |
| 27 | `D27_PROT_A` | 5 | 3.2 | 0.76 | 1.56 | +0.25 | +0.12 | +0.25 |
| 27 | `D27_PROT_B` | 5 | 3.7 | 0.84 | 1.36 | +0.16 | +0.03 | +0.16 |
| 27 | `D27_PROT_C90` | 5 | 5.3 | 0.78 | 1.55 | +0.07 | +0.12 | +0.27 |
| 28 | `D28_CONV` | 5 | 3.2 | 0.75 | 0.46 | +0.10 | +0.02 | −0.11 |
| 28 | `D28_OPEN` | 5 | 8.2 | 0.76 | 0.62 | −0.10 | +0.15 | −0.09 |
| 28 | `D28_PM` | 5 | 13.0 | 0.98 | 0.81 | +0.03 | +0.27 | +0.24 |
| 29 | `D29_NBANHL` | 6 | 5.3 | 0.50 | 1.02 | +0.40 | +0.68 | +0.23 |
| 29 | `D29_OPEN` | 5 | 4.1 | 0.59 | 0.29 | +0.00 | +0.07 | −0.01 |
| 29 | `D29_PM` | 7 | 1.1 | 0.09 | −0.07 | −0.12 | −0.11 | −0.61 |
| 29 | `D29_RETRY` | 5 | 1.0 | 0.09 | 0.07 | +0.07 | −0.01 | −0.99 |
| 30 | `D30_AM` | 5 | 1.2 | 0.13 | 0.05 | +0.05 | +0.05 | +0.05 |

- The two families that carry S943-1's lead (`D29_PM`, `D29_RETRY`) have one leg per game **and** 9% player legs. Both readings explain them equally.
- `D27_NBA_NO90` is a counter-example to every model: six legs per game, two thirds player legs, and it filled at the ask product.
- CLA-943 wrote that the effect "does not rest on that day" because the fixed-effect coefficient survives dropping Dec 29. That holds for the coefficient. It does not hold for forecast accuracy.

### 2.4 Within-wave nested pairs

A nested pair is two pregame fills on the same day within 30 minutes where every leg of the smaller ticket is on the larger one. Differencing the two removes the day and the wave. "Adjacent" means no third ticket sits between them. Target: `Δy = y_large − y_small`.

| Set | Pairs | Pairs adding a new game | Mean `Δu` / `Δy` | Median marginal credit | Full credit | Zone | Flat 0.60 credit | Player share | Stack |
|---|---|---|---|---|---|---|---|---|---|
| Adjacent, all | 19 | 4 | 1.21 / 0.42 | 0.69 | 0.782 | **0.502** | 0.506 | 0.581 | 0.587 |
| Adjacent, above 20x | 15 | 1 | 1.25 / 0.53 | 0.60 | 0.879 | **0.563** | 0.568 | 0.653 | 0.659 |
| Same, without the two `D28_OPEN` inversions | 13 | 1 | 1.32 / 0.55 | 0.60 | 0.711 | **0.177** | 0.187 | 0.365 | 0.386 |
| Adjacent, train | 8 | 1 | 1.47 / 0.56 | 0.57 | 0.711 | **0.183** | 0.211 | 0.398 | 0.413 |
| Adjacent, forward | 11 | 3 | 1.03 / 0.33 | 0.76 | 0.830 | 0.641 | **0.640** | 0.684 | 0.686 |

Cells from "Full credit" onward are RMSE of `Δy − predicted Δy`. Bias on the 13 clean pairs: zone −0.04, flat 0.60 +0.03, player share −0.05, stack −0.19.

- The median marginal credit above 20x is 0.60, the same number CLA-942 found on its own pair build.
- S943-1 over-predicts the step. Four pairs cross 3,000x posted and it over-predicts all four (for example `D26EVE_PROT_500X → 1000X`: actual +0.90, zone +0.97, stack +1.50). Three of those four are tickets without bids. Its 1.287 slope above 3,000x was fit on few train tickets and is the weak part.
- The two `D28_OPEN` inversions (`250X → 500X` +1.90, `500X → 1000X` −1.19) are the dominated rung CLA-942 reported; no model fits them.
- Only one pair above 20x adds a new game, and it is a no-bid NCAAB moneyline pair above 9,000x. Ladder construction never varies games within a wave, so this data cannot answer whether a leg in a new game is paid in full.

### 2.5 What would separate the two readings

No pregame ticket above 20x in the 148 on file is of either decisive kind:

| Design | Stack reading predicts | Player-share reading predicts | On file |
|---|---|---|---|
| (a) One leg per game, mostly player props (`psh` ≥ 0.8, `lpg` ≤ 1.5), 100x posted | `y` ≈ 0 | `y` ≈ 0.31 | 1 ticket, at 5x |
| (b) Three or more legs per game, team legs only (`psh` ≤ 0.2, `lpg` ≥ 3), 100x posted | `y` ≈ 0.19 | `y` ≤ 0.06 | none |

With a per-wave noise of about 0.3, roughly ten tickets in five waves over three days of either design would separate the readings at t = 3. Research workers cannot send RFQs or place tickets, so this is a note for Blaine and the Bet Placer, not an action.

---

## 3. Where the payout goes: quote width, markup, fee

For every forward fill with bids, `ln(1 / value per $1 at the mid) = spread cost + y + fee cost` exactly. Means per ticket, log units.

| Legs per game | Tickets | Legs | Staked | Median posted | Quote width | Maker markup | Fee | Total | Value per $1 at mid (stake-weighted) |
|---|---|---|---|---|---|---|---|---|---|
| ≤ 1.5 | 17 | 888 | $47.14 | 274x | 0.704 | 0.005 | 0.060 | 0.769 | $0.56 |
| 1.5–3 | 8 | 256 | $29.88 | 144x | 0.492 | 0.297 | 0.067 | 0.856 | $0.45 |
| 3–6 | 26 | 1,636 | $83.91 | 537x | 0.951 | 0.906 | 0.067 | 1.924 | $0.25 |
| 6+ | 20 | 1,846 | $81.14 | 886x | 1.665 | 0.902 | 0.067 | 2.634 | $0.13 |
| **All** | **71** | **4,626** | **$242.06** | 413x | **1.041** | **0.620** | **0.065** | **1.727** | **$0.30** |

The last column matches CLA-943 §5 cell by cell.

Per leg:

| Legs per game | Mean mid | Half quote width | Width cost per leg | Markup per leg | Total per leg | Leg hit rate needed to break even |
|---|---|---|---|---|---|---|
| ≤ 1.5 | 90.0% | 1.21¢ | 1.35% | 0.01% | 1.47% | 91.3% (+1.3 points) |
| 1.5–3 | 84.9% | 1.32¢ | 1.54% | 0.93% | 2.68% | 87.2% (+2.3) |
| 3–6 | 89.1% | 1.35¢ | 1.51% | 1.44% | 3.06% | 91.9% (+2.8) |
| 6+ | 91.3% | 1.66¢ | 1.80% | 0.98% | 2.85% | 93.9% (+2.6) |
| All | 89.9% | 1.45¢ | 1.60% | 0.95% | 2.65% | 92.3% (+2.4) |

"Needed" is the mean mid times `exp(total per leg)`, before any dependence credit (§4.4).

Reading:
- The largest cost is the same in every cell: each leg is bought about 1.2–1.7¢ above its mid, and a 50–90 leg ticket pays that 50–90 times. Stacking adds roughly two thirds as much again on the stacked cells.
- The one-per-game cell avoids the markup and still needs every leg to run 1.3 points over its mid. Pre-holdout only `*PROT` YES at 96¢+ and a few NO cells did that (CLA-943 §4.1); `*PROT` YES below 96¢, which is 49–58% of the stacked tickets' legs, ran 4.7 points **under**.
- The lever that moves all three costs at once is leg count: fewer legs at a given rung means fewer half-spreads, a smaller posted multiple and fewer stacked pairs. That is the trim-to-rung recommendation CLA-206 and CLA-943 already carry, with a second reason behind it.

---

## 4. Outcome side (pre-holdout, Dec 1–25)

### 4.1 Stack depth as a leg feature: bucket tables

Unique placed legs, hit − ask, standard errors clustered by game.

**Ask 90–98.5¢, by depth:**

| Depth (legs in the same game) | Legs | Games | Mean ask | Hit | Hit − ask (SE) | Brier vs ask |
|---|---|---|---|---|---|---|
| 1 | 177 | 129 | 92.6 | 88.1 | −4.5 (2.5) | 0.1066 |
| 2–3 | 236 | 112 | 92.5 | 93.2 | +0.8 (1.6) | 0.0632 |
| 4–6 | 567 | 87 | 92.2 | 92.4 | +0.2 (1.3) | 0.0696 |
| 7+ | 1,006 | 75 | 92.9 | 91.0 | −1.9 (1.1) | 0.0819 |

**Same band, by class and depth** (cells with 10 or more legs):

| Class | Depth 1 | 2–3 | 4–6 | 7+ |
|---|---|---|---|---|
| Game-line legs (totals, spreads, moneylines; boosters) | 155 legs: −3.6 (2.6) | 122: +0.9 (2.2) | 11: −0.6 (7.3) | 53: +0.6 (4.3) |
| Player NO ceilings | 15: −11.9 (10.2) | 50: +1.5 (3.4) | 340: +0.9 (1.4) | 698: −0.5 (1.2) |
| Unprotected YES props (tickets before the `*PROT` rule) | — | 62: −0.1 (3.4) | 151: +0.3 (2.2) | 89: −4.7 (3.8) |
| `*PROT` YES below 96¢ | — | — | 55: −5.1 (5.7) | 145: **−8.7 (3.2)** |
| `*PROT` YES 96¢+ | — | — | 10: 10 of 10 | 21: 21 of 21 |

**Other cuts:**

| Cut | Legs | Hit − ask (SE) |
|---|---|---|
| 80–90¢, depth 1 / 2–3 / 4–6 / 7+ | 260 / 333 / 588 / 787 | −2.3 (2.4) / +2.9 (1.6) / −1.7 (1.4) / +1.3 (1.3) |
| 90–98.5¢ without NCAAB, depth 1 / 2–3 | 27 / 133 | −11.0 (7.2) / +1.5 (2.0) |
| 90–98.5¢ player legs, one leg on the player | 1,544 (256 games) | −0.8 (0.8) |
| 90–98.5¢ player legs, two or more legs on the same player | 89 (16 games) | −3.7 (2.7) |

**Slope of the residual on ln(depth), class × band fixed effects, game-clustered:**

| Sample | Legs | Slope (SE) | t |
|---|---|---|---|
| 90–98.5¢, ask basis | 1,986 | +0.002 (0.010) | 0.2 |
| 80–90¢, ask basis | 1,968 | +0.007 (0.009) | 0.7 |
| All 80¢+, ask basis | 3,995 | +0.005 (0.008) | 0.6 |
| 90–98.5¢ without NCAAB | 1,733 | −0.004 (0.011) | −0.4 |
| 90¢+, **mid** basis, Dec 23–26 fills | 551 | −0.014 (0.015) | −1.0 |
| All 80¢+, mid basis, Dec 23–26 fills | 1,025 | −0.000 (0.016) | −0.0 |

Reading:
- The two depth cells that sit off their price are class effects. Depth 1 is 150 NCAAB legs out of 177, almost all game lines (the NCAAB shortfall CLA-177 measured). Depth 7+ is `*PROT` YES below 96¢ at −8.7 and unprotected YES at −4.7; NO ceilings at depth 7+ are flat on 698 legs.
- With class held fixed, depth has no slope on either basis.
- One caution for the price finding: before the holdout, the tickets that would have earned the one-per-game price were built from the worst-calibrated leg class on file. CLA-943's sealed test T3 is the check.

### 4.2 Walk-forward

Unique legs ordered by game date (16 dates). For each test date from the fourth on, offsets are the mean residual of earlier legs in the same cell (50 legs minimum, else zero); `p = ask + offset`. Brier difference against the ask, standard errors clustered by date; negative is better.

| Arm | 90–98.5¢ (1,777 legs, 13 dates; Brier at ask 0.0798) | 80–90¢ (1,663 legs, 13 dates; Brier at ask 0.1170) |
|---|---|---|
| Depth offsets | −0.00014 (SE 0.00018), t = −0.8; better on 5 of 13 dates | +0.00139 (0.00078), t = +1.8; better on 4 of 13 |
| Class offsets | +0.00006 (0.00039), t = +0.2 | +0.00067 (0.00028), t = +2.4 |
| Class × depth offsets | +0.00053 (0.00044), t = +1.2 | +0.00187 (0.00067), t = +2.8 |
| Class × depth against class alone | +0.00047 (0.00019), t = +2.4 (worse) | +0.00120 (0.00055), t = +2.2 (worse) |

No arm beats the ask. Adding depth to class makes the forecast worse in both bands. **REJECT** stack depth as a calibration feature for 90%+ legs, protected floors, NO ceilings and boosters.

### 4.3 Do legs in one game miss together

Per game, `M` = misses among our unique placed legs at 80¢+, `E` and `V` the mean and variance under independence with recentred probabilities. The correlation estimate is `Σ_g[(M − E)² − V] ÷ Σ_g[(Σ s)² − V]`, `s = sqrt(p(1 − p))`, split into pairs across entities and pairs inside one entity; SE from the ratio estimator over games.

| Sample | Games | Legs | All pairs ρ (SE) | Cross-player ρ (SE) | Same-player or same-series ρ (SE) |
|---|---|---|---|---|---|
| All | 304 | 3,968 | 0.020 (0.006) | **0.011 (0.005)** | 0.170 (0.029) |
| Without NCAAB | 157 | 3,508 | 0.018 (0.006) | 0.011 (0.005) | 0.129 (0.025) |
| NBA | 100 | 2,731 | 0.014 (0.006) | **0.007 (0.006)** | 0.128 (0.028) |
| NHL | 53 | 600 | 0.029 (0.021) | 0.025 (0.018) | 0.250 (0.114) |
| NCAAB | 147 | 460 | 0.284 (0.130) | −0.064 (0.050) | 0.742 (0.249) |
| NFL | 4 | 177 | 0.039 | 0.037 | 0.109 |

NFL has four games; its standard errors are not meaningful and are omitted. The same-entity pairs include nested rungs of one market on different tickets, so 0.13–0.17 is an upper bound for same-player pairs on one ticket.

Direct check on sets as placed: every (ticket, game) group of two or more legs, de-duplicated, observed all-hit count against the product of recentred probabilities.

| Sets | Count | Games | Observed all-hit | Expected, ask product | Expected, recentred | Observed ÷ recentred (SE) |
|---|---|---|---|---|---|---|
| All | 1,177 | 247 | 645 | 653.8 | 629.1 | 1.025 (0.041) |
| 2 legs | 367 | 195 | 265 | 254.0 | 250.2 | 1.059 (0.039) |
| 3–4 legs | 273 | 108 | 174 | 175.6 | 170.3 | 1.022 (0.058) |
| 5–7 legs | 303 | 98 | 142 | 154.8 | 145.5 | 0.976 (0.071) |
| 8+ legs | 234 | 65 | 64 | 69.3 | 63.0 | 1.015 (0.151) |
| NBA | 750 | 102 | 390 | 399.4 | 375.7 | 1.038 (0.053) |
| NHL | 248 | 53 | 132 | 131.5 | 134.4 | 0.982 (0.102) |
| NCAAB | 148 | 88 | 114 | 113.6 | 110.2 | 1.034 (0.058) |

Both views agree: a small positive dependence, of the order of one to four percent per same-game set, with NBA cross-player dependence not distinguishable from zero (in line with CLA-348 and CLA-958) and same-player pairs clearly positive.

### 4.4 Break-even correlation against the measured one

47 forward stacked fills (pregame, bids, 20x–3,000x posted, more than 1.5 legs per game).

| Legs per game | Tickets | Pair weight `W` (cross / same-player) | Mean markup `y` | Break-even ρ | Credit at NBA cross ρ 0.0066 | Credit, NBA split (0.0066 / 0.1275) | Credit, all-sport split (0.0114 / 0.1286) |
|---|---|---|---|---|---|---|---|
| 1.5–3 | 8 | 6.1 / 0.0 | 0.297 | 0.048 | 0.04 | 0.04 | 0.07 |
| 3–6 | 22 | 18.5 / 0.2 | 0.512 | 0.028 | 0.12 | 0.15 | 0.23 |
| 6+ | 17 | 48.6 / 2.9 | 0.585 | 0.011 | 0.34 | 0.69 | 0.92 |
| **All stacked** | **47** | 27.3 / 1.1 | **0.502** | **0.018** | **0.19 (37%)** | **0.32 (65%)** | **0.46 (91%)** |

Credits are in log units, the same unit as `y`. The standard error of the cross-player ρ (0.005–0.006) times `W` gives about ±0.16 on the all-stacked credit.

Reading:
- The maker's stack markup is the same order of magnitude as the extra joint-hit chance that stacking buys. Point estimates say a third to nine tenths of it comes back.
- The interval includes "nothing comes back" and "all of it comes back". The claim that stacking destroys 20–60% of payout (CLA-943 §2.5 table read as loss) is an upper bound, not an estimate.
- At 6+ legs per game the markup is at or below the credit on two of three scenarios. At 1.5–3 per game the markup is three to seven times the credit: light stacking is the worst-priced structure on this evidence, on 8 tickets.
- This changes CLA-943 §5. With the credit, value per $1 at the mid in the stacked cells becomes $0.28–$0.31 (3–6 per game, from $0.25) and $0.18–$0.33 (6+, from $0.13). Still far below $1.

### 4.5 Slate supply

Games and legs appearing on any ticket placed that day (a lower bound on what the pool held), and the in-range forward fills.

| Placed | Games in the day's tickets | Unique legs at 90¢+ (games) | Tickets | Median legs | Actual lpg | Lowest feasible lpg | S943-1 keep, actual → feasible | Actual mean `y` |
|---|---|---|---|---|---|---|---|---|
| Dec 27 | 22 (NBA 14, NHL 5, NFL 3) | 352 (18) | 21 | 59 | 5.1 | 3.1 | 0.62 → 0.71 | 0.31 |
| Dec 28 | 29 (NHL 18, NBA 10, NFL 1) | 213 (29) | 15 | 70 | 8.1 | 2.2 | 0.54 → 0.80 | 0.63 |
| Dec 29 | 158 (NCAAB 115, NHL 24, NBA 18, NCAAF 1) | 572 (156) | 23 | 71 | 2.8 | 1.0 (1.6 without NCAAB) | 0.79 → 1.00 (0.92) | 0.32 |

- "Feasible" is a count bound: it assumes each game can supply its share of acceptable legs, which is not checked here.
- On Dec 28 the tickets drew 70 legs from 5–12 games while 29 were in play. If the stack reading is right, that is 0.39 log units of markup; less the dependence credit for that day (0.31 to 0.86 by scenario), the net gain from spreading is between −0.47 and +0.08. On Dec 27 it is 0.14 less a credit of 0.13–0.27.
- So "spread the legs out" is not a certified improvement in expected payout. It is certified to lower the maker's markup if the stack reading holds, and it forfeits a correlation credit of about the same size.
- Standing-orders context: Blaine's rule list has "no per-game leg cap", and men's NCAAB legs are allowed since Dec 29, 9:06 AM PT (§7). Ticket structure is his call.

---

## 5. Sealed forecast addendum (scored when Blaine opens Dec 27+)

File: `CLA-972_scripts/sealed_forecast_addendum_dec27_30.json`, frozen 08:15 AM PT Dec 30, prices only. It adds three tests to CLA-943's T1–T6 and changes none of them.

**T7 depth null.** Unique forward legs at 90–98.5¢ with a bid, not in play, by depth:

| Depth | Legs (games) | Mean mid | Expected hits at the mid (binomial SD) | Without NCAAB: legs, expected hits |
|---|---|---|---|---|
| 1 | 249 (101) | 90.3 | 224.9 (4.7) | 60, 54.5 |
| 2–3 | 96 (44) | 90.9 | 87.2 (2.8) | 79, 71.7 |
| 4–6 | 164 (33) | 90.7 | 148.8 (3.7) | 164, 148.8 |
| 7+ | 448 (32) | 91.2 | 408.8 (6.0) | 448, 408.8 |

Pre-registered reading: within class, hit − mid at depth 7+ minus hit − mid at depth ≤ 3 lies inside ±4 points. `*PROT` YES below 96¢ at depth 7+: 188 legs, 170.7 expected at the mid, 162.2 under CLA-943's haircut; 166 or fewer supports the haircut.

**T8 dependence.** Recompute the cross-player ρ of §4.3 on the forward legs and pool it with the pre-holdout estimate. At or above 0.018: treat the stack markup as a fair correlation price and stop reporting it as avoidable. At or below 0.005: treat it as mostly a charge. Between: undecided.

**T9 within-wave.** On the next ten clean adjacent nested pairs above 20x, S943-1 must not lose to the zone curve on RMSE of `Δy`; otherwise its `h3` term is retired.

---

## 6. Deliverables

### 6.1 Feature definitions (C972 cost row; shadow, never a gate)

| Field | Definition |
|---|---|
| `spread_cost` | `Σ ln(ask_i / mid_i)` over legs with a bid; null if any leg has none |
| `markup_zone`, `markup_stack`, `markup_pshare` | `0.149·h1 + 0.284·h2 + 0.407·h3`; `0.106·h1·ln(lpg) + 1.287·h3`; `0.194·h1·psh + 1.401·h3` |
| `fee_cost` | `ln(1 + 0.07·(1 − price_hat))`, `price_hat = A · exp(markup_zone)` |
| `total_cost_hat` | `spread_cost + markup_zone + fee_cost`; `value_per_usd_mid_hat = exp(−total_cost_hat)` |
| `per_leg_need_pts` | `mean_mid · (exp(total_cost_hat / n) − 1) · 100` |
| `W_cross`, `W_same` | pair weights of §1.4, split by entity |
| `rho_break_even` | `markup / (W_cross + W_same)`, for each markup |
| `dep_credit_lo`, `dep_credit_hi` | `0.0066 · (W_cross + W_same)`; `0.0114 · W_cross + 0.1286 · W_same` |
| `lpg`, `psh`, `epg`, `lpe`, `max_legs_one_game` | structure fields of §1.4 |
| flags | `LEG_WITHOUT_BID`, `IN_PLAY_LEGS_MODEL_NOT_VALID`, `LIGHT_STACK_1P5_TO_3` (information only) |

Thresholds: knots 20x / 300x / 3,000x; entity for a player leg is game + the third ticker segment; probabilities capped at 0.995 in `W`. All coefficients are frozen as of Dec 30 and must not be refit in place.

### 6.2 Pseudocode

```
for each candidate ticket (pregame):
    A = prod(ask_i); u = ln(1/A); lpg = n / n_games; psh = n_player_legs / n
    m_zone, m_stack, m_pshare = the three frozen forms
    if every leg has a bid:
        mid_i = (ask_i + bid_i) / 2
        spread_cost = sum(ln(ask_i / mid_i))
        for each game: r_i = (1 - mid_i) / mid_i
            W_game  = ((sum sqrt(r_i))^2 - sum r_i) / 2
            W_same  = sum over entities of ((sum sqrt(r_i))^2 - sum r_i) / 2
        W_cross = sum(W_game) - sum(W_same)
        rho_be  = m / (W_cross + W_same)      for m in the three forms
        dep_lo, dep_hi = 0.0066 * W, 0.0114 * W_cross + 0.1286 * W_same
    log one row; after the fill log y = ln(P/A) and y - m for each form
never block, reorder or reprice anything from this row
```

### 6.3 Prototype

`CLA-972_scripts/cla972_ticket_cost_shadow.py` — pure Python, standard library only, reads one ticket as JSON on stdin and prints one row; `--selftest` holds the fixture below. **Not executed** in this session (the runner refuses Python). Fixture values were computed in `jq`: 60 legs at ask 0.93 / bid 0.91, twelve games, five legs per game, one leg per player → posted 77.81x, `h1` 1.35851, `markup_zone` 0.20242, `markup_stack` 0.23176, `markup_pshare` 0.26355, `spread_cost` 0.64865, `fee_cost` 0.06663, `total_cost_hat` 0.91770, `per_leg_need_pts` 1.40714, `W_cross` 10.43478, break-even ρ 0.01940 (zone) and 0.02221 (stack), `dep_credit_lo` 0.06887, `dep_credit_hi` 0.11896.

### 6.4 Shadow output schema (`cla972_ticket_cost_shadow.v1`, one JSON line per ticket)

```
{"schema": "cla972_ticket_cost_shadow.v1", "ticket_id": "...", "status": "OK|NO_PRICE|NO_BID", "phase": "pre|live",
 "n_legs": 60, "n_games": 12, "lpg": 5.0, "psh": 1.0, "epg": 5.0, "lpe": 1.0, "max_legs_one_game": 5,
 "ask_product": 0.012852, "posted_mult": 77.81, "u": 4.35424, "mean_mid": 0.92,
 "markup_zone": 0.20242, "markup_stack": 0.23176, "markup_pshare": 0.26355,
 "spread_cost": 0.64865, "fee_cost": 0.06663, "total_cost_hat": 0.9177,
 "value_per_usd_mid_hat": 0.3994, "per_leg_need_pts": 1.407,
 "W_cross": 10.43478, "W_same": 0.0, "rho_break_even_zone": 0.0194, "rho_break_even_stack": 0.02221,
 "dep_credit_lo": 0.06887, "dep_credit_hi": 0.11896, "flags": [],
 "fill_price": null, "y": null, "resid_zone": null, "resid_stack": null, "resid_pshare": null}
```

It extends, and does not replace, `cla943_stack_price_shadow.v1`.

### 6.5 Promotion criteria (replaces CLA-943 §6.5 where marked; any live change still needs Blaine's yes)

| Gate | Requirement | Status today |
|---|---|---|
| P1 scoring set | pregame, bid on every leg, 20x–3,000x posted, frozen coefficients | unchanged |
| P2′ forward accuracy (replaces P2) | at least 8 new fill days and 80 tickets; candidate beats the zone curve **and** the player-share control with a paired, wave-clustered t of −3.0 or better; absolute bias ≤ 0.10 | 3 days; t = −1.5 and −0.3 |
| P3 forward coefficient | CLA-943's day-fixed-effect test with leg-mix controls, t ≥ 3.0 | t = 1.7 (CLA-943) |
| P4′ separation (replaces P4) | at least 10 tickets in 5 waves over 3 days of design (a) or (b) in §2.5, if Blaine chooses to place such tickets | 0 above 20x |
| P6 within-wave (new) | on at least 10 new clean adjacent nested pairs above 20x, RMSE of `Δy` no worse than the zone curve | fails: 0.39 vs 0.18 on 13 pairs |
| P7 dependence (new) | after unsealing, pooled cross-player ρ with SE ≤ 0.003, read as in T8 | SE 0.005 |
| P5 outcome guard | CLA-943's T2 / T3 | sealed |
| Kill | S943-1 loses to the zone curve over the next 8 fill days, or fails T9 | — |
| C972 cost row | reporting only; nothing to promote. Retire it if `total_cost_hat` misses realized `ln(1/value)` by more than 0.5 RMSE over 8 fill days | new |

Fallback if nothing passes after 8 days: report fills with the zone curve, the simplest model, which is within noise of the others and best inside waves.

---

## 7. Corrections to CLA-943 and notes for Blaine

1. **NCAAB legs on Dec 29–30 tickets were allowed.** CLA-943 §7 item 1 flagged 1,258 NCAAB leg slots against the runbook. `BLAINE_STANDING_ORDERS.md` line 49 records that Blaine lifted the ban on Dec 29 ("we don't have a no college rule"); a sibling note times it at 9:06 AM PT with the first NCAAB ticket at 9:13 AM. Not a breach. CLA-943 §2.5 "NCAAB legs are excluded from live tickets by standing order" is stale for the same reason. `CLAUDE_TWIN_RUNBOOK.md` still carries the old sentence.
2. **"In place of the zone curve" is withdrawn** (§2.3, §2.4). Run the three forms side by side.
3. **CLA-943 §5 assumed independent legs.** With the measured dependence the stacked cells are worth somewhat more than stated (§4.4). The ordering of the cells does not change.
4. **Leg count is the cost driver that shows up everywhere:** 60% of the cost at the mid is quote width paid once per leg. Fewer legs per rung, and legs with tight quotes, cut more than restructuring does.
5. **`*PROT` YES below 96¢ remains the only class clearly under its price,** and it is concentrated in the deepest stacks: −8.7 points (SE 3.2) on 145 legs at depth 7+. The class, not the depth, is the problem (§4.1).
6. **Dabble.** Nothing on the price side applies (no RFQ, fixed payout table). The dependence estimate was measured on 80–98¢ legs and should not be carried to 16-leg Dabble slips; CLA-958 found no slip-level factor there.

---

## 8. Multiple-testing ledger, unverified items, files

**Looks taken this pass: 52.** Price models scored forward: 5 frozen (§2.1), 10 train-fit forms (§2.2) plus 3 discarded first fits of F3–F5 on the uncorrected table. Paired comparisons: 5. Nested-pair cuts: 5 sets × 5 models, counted as 5. Outcome side: 5 bucket cuts, 6 slopes, 6 walk-forward arms, 2 correlation estimators, 1 set-level table, 3 credit scenarios, 1 supply bound. Nothing is promoted, so no threshold is being cleared by selection; the one result chosen after seeing data is the emphasis on the player-share control. Ledger: `CLA-972_scripts/multiple_testing_ledger.jsonl`.

**Could not verify:**
- Anything about outcomes on Dec 27+ games (sealed).
- Whether one leg per game or team-leg content drives the Dec 29 prices (no separating ticket).
- Same-player correlation for pairs on one ticket (the estimate mixes in nested rungs across tickets).
- Per-game supply of acceptable legs behind the "feasible" bound.
- The fee formula (inferred by CLA-884) and maker identities (not logged).
- MLB: no legs. NFL: 4 games pre-holdout. NCAAF: 14 forward legs.
- The Python prototype (unexecuted).

**Files** (all under `research/claude_architect/reports/CLA-972_scripts/`):

| File | Content |
|---|---|
| `tk972.jsonl` | 193 fills with structure fields: `ne`, `npl`, class counts, `sspr`, `lnmid`, `wsum`, `mlnk`, leg list |
| `w972.jsonl` | per-fill pair weights `W`, `Ws`, same-entity pair count |
| `np972.jsonl` | 29 nested pairs with actual and predicted `Δy` for five models |
| `le972.jsonl` | 8,190 pre-holdout graded ticket-leg rows with depth `kg` and same-player count `ke` |
| `ul972.jsonl` | 4,626 unique pre-holdout legs with class, band, depth bucket |
| `sealed_forecast_addendum_dec27_30.json` | tests T7–T9 |
| `cla972_ticket_cost_shadow.py` | prototype (unexecuted) with self-test fixture |
| `multiple_testing_ledger.jsonl` | every look taken |
| `README.md` | how each file was built and the `jq` logic of each pass |

Heavy compute: none needed; every pass ran in seconds on small JSON files, so nothing was offloaded.
