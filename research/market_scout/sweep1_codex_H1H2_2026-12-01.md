# Market Scout Sweep 1 — Codex Manager follow-up: H1, H2 (and H4) under the frozen prereg

**Written:** Tuesday, December 1, 2026, ~4:40 AM PT (America/Los_Angeles)  
**By:** Codex Manager, running Jobs A and B of `research/market_scout/codex_handoff_sweep1.md` (Job C skipped, done in-house by sweep 2)  
**Rules obeyed:** `research/market_scout/prereg_2026-12-01_sweep1.md` (buckets §3, snapshot rule §2, side rule and alt/main definitions §3–4, bootstrap 2,000 event resamples seed 20261201, chronological 50/50 split by event start, labels §5).  
**Safety:** no bets, no Kalshi trading or portfolio calls, no external sends. Live `master.db` was only read (`mode=ro`, one short index-led statement per event, ~42 s total, `nice 19` / `ionice -c3`). Nothing was written to any live DB or protected process. Official settlements came from Kalshi's **public** market-data endpoints (`GET /markets`, `GET /events`, `status=settled`, no auth).  
**Scripts and outputs (not committed, scratch):** `/workspace/scratch/market_scout_2026-12-01/codex_h1h2/` (`extract.py`, `fetch_settle.py`, `analyze.py`, `report.py`, `chalk.py`, `h1h2_results.json`, `tables.txt`, settlement JSONs).

## Headline

| Hypothesis | Verdict | Key numbers |
|---|---|---|
| **H1** fee-adjusted favorite-longshot bias, YES at the ask | **Confirmed (high) as a negative edge in every pooled price bucket.** No bucket has positive net edge for a taker. Longshots are the most overpriced. | L1 −16.5% [−20.9, −12.0], n=47,524 / 588 events; L2 −10.9%; mid −6.0%; F1 −4.6%; F2 −2.7% [−4.1, −1.4]; F3 −2.9%; F4 −6.1%. All split halves same sign. |
| **H2** Kalshi vs devigged Pinnacle / sharp book on alt and main spreads/totals | **Vs Pinnacle and on alt lines: untestable** (no Pinnacle or other sharp game lines in `master.db`; books carry only one main line). **Main lines vs DraftKings-dominated consensus: not confirmed (low).** | 42 settled spread/total trades by the side rule, +10.4% [−20.5, +41.9], 41 events. 40 of 42 are DraftKings-only, which the prereg bars as the sharp primary. Price disagreement only: Kalshi ask sits ~0.5–0.7¢ **above** the devigged DK price on average, and below it on only 25–31% of sides. |
| **H4** time-to-tip drift (bonus, same series) | **Systematic, not tradable.** YES asks drift *down* into tip, so buying earlier costs ROI. Both early and close ROI are negative. | From T−6h: mean drift −0.39¢ [−0.46, −0.33], n=106,322 / 587 events. Early-minus-close ROI is −1.00 pp [−1.17, −0.84] at T−6h, −0.44 pp at T−3h, −0.15 pp at T−1h, −0.07 pp at T−30m. Same sign in both halves. |

Bottom line for the bankroll: **buying Kalshi singles at the pregame ask loses money at every price level after fees.** Even before fees, YES hit rates sit below the ask. The ask is not a fair probability; treat it as a cost floor. This is the market-wide version of the standing coaching note that prop-floor legs keep missing (see the chalk table below).

---

## Job A — data actually used

**Kalshi quotes exist in `master.db`.** Distinct `book` values checked through the `(event_id, …)` indexes (no full scan): DraftKings, Kalshi, Bovada, Dabble, Pinnacle, Underdog, FanDuel. Kalshi rows come from raw public Kalshi API receipts (`receipts.source_url` = `api.elections.kalshi.com/...`; every row used was checked against its receipt).

- **Game lines (ML, SPREAD, TOTAL):** the `ask` column holds the **raw Kalshi `yes_ask` / `no_ask` in dollars** (`app.py` `refresh_kalshi`). The `price` column on those rows is a fee-loaded American number and was **not** used. Rows with a null `ask` (decimal "price" replayed from `line_snapshot`) were dropped. On SPREAD, `(team, −X)` is the YES of "team wins by over X" and `(other team, +X)` is its NO. On TOTAL, `over` is YES and `under` is NO. ML rows are each team market's YES.
- **Props:** `price` holds the raw Kalshi `yes_ask` (over, "Player: N+", line = N − 0.5) and `no_ask` (under), in dollars (`recorder/kalshi_refresh.py` → `kalshi_alt.parse_market`).
- **Unit check (two-sided sums at the snapshot, same receipt):** ML home+away median 1.01 (p5 1.00, p95 1.02, n=597); SPREAD YES+NO median 1.01 (n=10,223); TOTAL 1.01 (n=10,586); props 1.02 (p95 1.09, n=94,680). The units are dollars; no rescaling was needed.
- **Tip:** `events.start_utc` (ESPN scheduled start, `completed=1`). **Not** Kalshi `close_time`. Scheduled start is at or before the real tip, so "last ask ≤ start − 120 s" is conservative.
- **Snapshot rule:** for each market-side, the last ask with `fetched_at ≤ start − 120 s`. One extra guard: the row must come from the **latest Kalshi receipt for that market family before the cutoff**. The game-line writer drops asks outside 0.04–0.96, so a side that vanished from the last pull must not be scored at a stale earlier price. This guard dropped 2,578 YES sides.
- **Settlement:** official Kalshi `settlement_value_dollars` per market. Yes = $1, no = $0, and scalar DNP prop settlements use the fair value per the combo/market rules, applied to 1,547 scored sides. Settled pulls: 20 series, 612 Kalshi event tokens mapped to our events (0 unmatched, 0 conflicting keys). **Every** H1 side found its settlement.
- **Coverage:** 612 completed NBA/NHL/NFL events in `master.db` (NBA 275, NHL 264, NFL 73), with start times from Oct 20 to Nov 30, 2026 (2 MLB events excluded). 597 of them have a scorable YES side at the snapshot. **No NCAAB or NCAAF events exist in `master.db`**, so those sports are untestable here.
- **Fee:** primary = `ceil_to_centicent(C·P + 0.07·C·P·(1−P)) − C·P` with C=1. Sensitivity = official 1-contract table `ceil_to_cent(0.07·P·(1−P))`. ROI = Σ(settle − cost) / Σcost with cost = ask + fee.
- **Staleness of the last pregame ask:** median 69 min before scheduled start, p90 7.2 h, max 34 h. A freshness sensitivity (ask ≤ 60 min old) is shown below.

### `pm.db` / slim candle db (the handoff's step 4)

The unit fix is verified: on 1,721 same-timestamp hourly candles for two-market events, raw `yes_ask` sums have median 0.0104, so ×100 gives median **1.04** (p5 1.01, p95 1.27). **The tip join is missing, so this source cannot score H1:** only 22 of the 1,342 priced markets (11 NFL **preseason** games, Aug 2026) carry `game_start`. The 2024-25 and 2025-26 NBA/NHL markets have no official tip time in the slim db, `game_lines.db` (dates only) or `nfl_games.csv` (no preseason). `close_time` was not used. Eleven events is below the n_events ≥ 15 CI floor, so pm.db was not scored. `master.db` above supersedes it for Oct 20 – Nov 30, 2026.

## H1 — results (YES at the snapshot ask, one contract, net of fee)

### Pooled across sports, by prereg bucket

| Bucket | n sides | events | cost | ROI | 95% CI (event bootstrap) | 1st / 2nd half | Label |
|---|---:|---:|---:|---:|---|---|---|
| L1 [0.01,0.20) | 47,524 | 588 | $4,846.61 | −16.52% | [−20.9%, −12.0%] | −17.7% / −15.5% | High (negative) |
| L2 [0.20,0.40) | 27,130 | 594 | $8,164.12 | −10.90% | [−13.7%, −8.3%] | −11.9% / −10.0% | High (negative) |
| mid [0.40,0.60) | 19,575 | 592 | $9,938.41 | −5.97% | [−8.1%, −3.8%] | −7.5% / −4.7% | High (negative) |
| F1 [0.60,0.80) | 15,775 | 589 | $11,154.25 | −4.59% | [−6.3%, −3.0%] | −4.0% / −5.1% | High (negative) |
| F2 [0.80,0.90) | 7,761 | 586 | $6,621.45 | −2.73% | [−4.1%, −1.4%] | −2.8% / −2.7% | High (negative) |
| F3 [0.90,0.95) | 3,293 | 406 | $3,043.89 | −2.87% | [−4.4%, −1.4%] | −3.3% / −2.5% | High (negative) |
| F4 [0.95,0.99] | 1,550 | 320 | $1,498.61 | −6.08% | [−8.9%, −3.5%] | −7.6% / −4.4% | High (negative) |

Hit rate vs mean ask vs fee-adjusted break-even (pooled):

| Bucket | Hit | Mean ask | Break-even (ask+fee) |
|---|---:|---:|---:|
| L1 | 8.51% | 9.60% | 10.20% |
| L2 | 26.81% | 28.68% | 30.09% |
| mid | 47.74% | 49.04% | 50.77% |
| F1 | 67.46% | 69.24% | 70.71% |
| F2 | 82.99% | 84.40% | 85.32% |
| F3 | 89.78% | 91.91% | 92.44% |
| F4 | 90.81% | 96.44% | 96.68% |

### By sport × bucket (primary prereg cut)

| Sport, bucket | n | events | ROI | 95% CI | halves | Label |
|---|---:|---:|---:|---|---|---|
| NBA L1 | 21,568 | 265 | −17.17% | [−22.2, −11.7] | −21.3 / −13.7 | High (neg) |
| NBA L2 | 15,990 | 268 | −11.43% | [−14.7, −8.2] | −12.9 / −10.2 | High (neg) |
| NBA mid | 12,329 | 266 | −6.59% | [−9.2, −4.0] | −8.6 / −4.9 | High (neg) |
| NBA F1 | 11,473 | 267 | −4.99% | [−6.9, −3.1] | −5.5 / −4.6 | High (neg) |
| NBA F2 | 6,132 | 266 | −2.97% | [−4.5, −1.6] | −3.4 / −2.6 | High (neg) |
| NBA F3 | 2,955 | 264 | −2.75% | [−4.3, −1.2] | −3.3 / −2.3 | High (neg) |
| NBA F4 | 1,462 | 260 | −6.41% | [−9.5, −3.6] | −7.9 / −4.9 | High (neg) |
| NFL L1 | 9,018 | 73 | −18.97% | [−31.4, −5.0] | −21.2 / −16.9 | High (neg) |
| NFL L2 | 5,111 | 73 | −10.94% | [−18.3, −3.6] | −10.8 / −11.0 | High (neg) |
| NFL mid | 3,868 | 73 | −5.45% | [−11.5, +0.5] | −6.2 / −4.8 | Medium |
| NFL F1 | 3,176 | 73 | −4.45% | [−8.8, +0.1] | −3.5 / −5.3 | Medium |
| NFL F2 | 1,265 | 73 | −2.51% | [−6.9, +1.5] | −1.4 / −3.7 | Low / not confirmed |
| NFL F3 | 266 | 72 | −4.15% | [−10.5, +1.3] | −4.5 / −3.6 | Medium |
| NFL F4 | 75 | 52 | +0.00% | [−5.4, +4.1] | −2.9 / +4.3 | Low / not confirmed |
| NHL L1 | 16,938 | 250 | −13.82% | [−20.6, −6.9] | −9.0 / −18.1 | High (neg) |
| NHL L2 | 6,029 | 253 | −9.41% | [−15.3, −3.8] | −7.9 / −10.8 | High (neg) |
| NHL mid | 3,378 | 253 | −4.26% | [−8.9, +0.1] | −4.5 / −4.1 | Medium |
| NHL F1 | 1,126 | 249 | −0.77% | [−6.4, +4.7] | +5.4 / −6.7 | Low / not confirmed |
| NHL F2 | 364 | 247 | +0.62% | [−4.2, +5.3] | +3.5 / −2.1 | Low / not confirmed |
| NHL F3 | 72 | 70 | −3.04% | [−11.9, +4.5] | +0.2 / −6.5 | Low / not confirmed |
| NHL F4 | 13 | 8 | −3.33% | CI unstable, n_events < 15 | — | Low |

**Fee sensitivity (1-contract cent table):** every number moves 0.4–3.6 pp more negative. NFL F1 and mid, and NHL mid, then become High (negative). No slice moves from negative to positive.

**Freshness sensitivity (last ask ≤ 60 min before start):** same picture. NBA F2 (−0.5%) and F3 (+0.0%) lose significance, NBA L1/L2/mid/F1/F4 stay High negative, NFL F1/F2/L2/mid become High negative, and NHL L1/L2/mid stay High negative. No bucket turns significantly positive.

### By market type (pooled)

| Type | n | events | ROI | 95% CI | Label |
|---|---:|---:|---:|---|---|
| moneyline (both team YES) | 1,194 | 597 | −3.92% | [−4.0, −3.9]* | High (neg) |
| main spread | 554 | 554 | −3.13% | [−11.7, +5.6] | Low |
| main total | 457 | 457 | −3.46% | [−12.5, +5.5] | Medium |
| alt spread | 10,762 | 590 | −3.27% | [−9.5, +3.1] | Low |
| alt total | 10,213 | 590 | −8.56% | [−14.0, −3.4] | High (neg) |
| prop: points | 21,723 | 478 | −7.09% | [−9.4, −4.8] | High (neg) |
| prop: rebounds | 12,828 | 245 | −5.25% | [−7.2, −3.2] | High (neg) |
| prop: assists | 9,763 | 245 | −5.41% | [−7.7, −3.2] | High (neg) |
| prop: threes | 13,436 | 245 | −6.28% | [−8.8, −3.9] | High (neg) |
| prop: PRA | 7,919 | 245 | −9.26% | [−12.0, −6.4] | High (neg) |
| prop: NHL goals | 14,315 | 233 | −9.66% | [−14.0, −5.5] | High (neg) |
| prop: NFL receptions | 5,684 | 72 | −13.07% | [−18.8, −7.2] | High (neg) |
| prop: NFL reception yds | 8,696 | 72 | −8.53% | [−14.3, −2.6] | High (neg) |
| prop: NFL rush yds | 3,774 | 72 | −5.73% | [−12.7, +1.4] | Medium |
| prop: NFL pass yds | 1,290 | 72 | −3.46% | [−14.8, +8.2] | Medium |

\*The moneyline CI is mechanically tight because both team YES markets of every game are bought. The loss is then roughly the two-sided overround plus fees. This reflects that overround, not a bias.

Main vs alt follows the prereg: main is the line quoted by the most non-Kalshi books within ±15 min of the Kalshi snapshot, with ties going to the line closest to 50/50. Lines with no book quote in the window are labeled "(main unknown)"; none occurred at the snapshot. The books are DraftKings, plus Bovada and FanDuel on a few NBA/NHL dates.

**Chalk and 70–90% legs (directly relevant to ticket construction and the Nov 30 coaching note):**

| Slice | n | events | Hit | Mean ask | ROI | 95% CI | halves |
|---|---:|---:|---:|---:|---:|---|---|
| Props, ask 0.70–0.90 | 12,612 | 433 | 77.90% | 79.43% | −3.30% | [−4.6, −2.0] | −3.7 / −3.0 |
| Props, ask 0.90–0.99 | 3,629 | 313 | 89.94% | 93.52% | −4.26% | [−6.0, −2.7] | −4.7 / −3.8 |
| Game lines, ask 0.70–0.90 | 2,736 | 589 | 78.03% | 80.07% | −3.86% | [−7.9, −0.0] | −2.5 / −5.1 |
| Game lines, ask 0.90–0.99 | 1,214 | 408 | 90.61% | 92.88% | −2.93% | [−6.2, −0.0] | −4.0 / −1.9 |

Every leg priced at 90¢+ is overpriced by 2–4 points, and prop floors are the worst offenders. NBA threes F4 hit far below price (−29%, n=88, Medium) and NBA PRA F4 −24% (n=36). Stacking 10–40 of these legs compounds the shortfall multiplicatively.

### Slice-hunting caveat (prereg §5)

135 sport × type × bucket slices were computed. 42 meet the High rule, and 41 of them are **negative**. The one positive High slice is **NFL alt spread, mid bucket: +20.4% [+0.3, +40.6], n=281 sides / 73 events, halves +32.7 / +7.0**. NFL alt spread F1 is +18.5% (Medium). With 135 slices, a single positive pass at the CI edge is about what chance alone predicts. Only 73 NFL games (Oct 23 – Nov 30) are involved, and alt-spread sides within a game move together. **It is not promoted.** If anyone wants it, it needs its own prereg and a forward holdout starting Dec 2.

### Exploratory (not preregistered): the NO side at the same snapshot

Buying the NO side (under, or the +X spread side) also loses in every pooled bucket. L1 −14.9%, L2 −11.3%, mid −5.9%, F1 −2.9%, F2 −3.0%, F3 −2.1%, F4 −2.9%, all CIs excluding 0. NO on main/alt **totals** in F1 was +3.2% [−2.1, +8.6] (n=1,964), with no CI support. Neither side of a Kalshi market is a taker edge at the ask. The asymmetry is the bid-ask spread plus the fee plus a longshot premium.

## H2 — Kalshi vs devigged books

**What exists in `master.db` (index-led per-event survey, all 659 events):**
- **Pinnacle:** player props only (NBA 102k, NHL 192k, NFL 54k rows). **Zero ML, spread or total rows.**
- **Circa, BookMaker, BetOnline:** absent.
- **Two-way game lines:** DraftKings (one main spread, total and ML per snapshot; ~31k rows each pregame), plus Bovada (610) and FanDuel (~680) on a handful of dates. **No book quotes alt spreads or alt totals.**
- **Dabble:** props only (pick'em), no game lines. Dabble on spreads/totals is untestable.

Per prereg §4 H2, the fallback was "multi-book vig-removed consensus of all books with both sides at that snapshot". Matching followed the prereg: same event, family, exact line and side, both sides from the same book receipt, book snapshot within ±15 min of the Job A Kalshi ask. Devig was proportional two-way. Side rule: take the Kalshi side whose ask+fee is below the consensus devig probability; if both clear, take the larger gap.

- Kalshi game-line sides at the snapshot: 40,989 had **no book pair at the same line within 15 min**. These are nearly all alt lines, so **H2-alt is untestable**: there is no two-way book price for any alt spread or total.
- Matched market units: 1,621. Units where neither side cleared the fee: 1,545. Side-rule trades: 76 (34 ML YES; total 15 YES / 11 NO; spread 11 YES / 5 NO). Book set on those trades: DraftKings only 70, FanDuel 1, Bovada 1, DK+FanDuel 1, all three 3.
- **Spreads and totals (the H2 scope), all trades:** n=42 / 41 events, ROI **+10.4% [−20.5%, +41.9%]**, halves +26.3 / −4.1. **Low / not confirmed.** Multi-book subset: n=1. The DK-only subset is barred as the sharp primary.
- By sport and type, every cell has n ≤ 17. NBA main total −16.8% (n=17), NHL main total +78% (n=7), NHL main spread +36% (n=6), NFL main spread +0.5% (n=4). All are Low or CI-unstable.
- Moneyline (outside H2 scope, exploratory): n=34, NBA −79% (n=19). Noise.
- **Price disagreement only (quote, no settlement):** Kalshi's raw ask minus the devigged book probability is +0.47¢ to +0.72¢ on average in every sport × family cell (NBA ML +0.50¢, NBA spread +0.60¢, NBA total +0.61¢, NHL total +0.72¢, NFL ML +0.53¢…). The Kalshi ask is below the book's fair price on only 25–31% of sides, and almost never by more than the fee: the mean claimed gap on trades was +0.45¢. On main lines Kalshi tracks DraftKings's devigged line closely, slightly on the expensive side.

**What is missing for a real H2 test:**
1. **Pinnacle, or any sharp, game lines** (ML, main and alt spreads/totals) captured into `master.db` with timestamps. The current Pinnacle feed is props only.
2. **Two-way alt-line prices from any book.** Without them, "alt H2" cannot exist. The Odds API `alternate_spreads` / `alternate_totals` markets would provide them, but that is a paid-credit decision for Blaine's data owners, not taken here.
3. A Pinnacle-props vs Kalshi-props comparison **is** possible from the current data: 348k Pinnacle prop rows overlap Kalshi prop ladders. It is outside H2's preregistered scope (spreads/totals), so it was not run. It is the cheapest next prereg.

## H4 — drift (same joined series, YES sides, family-latest guard at both times)

| From | n | events | mean drift to close | 95% CI | mean \|drift\| | ROI early | ROI close | early − close | 95% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| T−6h | 106,322 | 587 | −0.39¢ | [−0.46, −0.33] | 1.18¢ | −7.35% | −6.35% | −1.00 pp | [−1.17, −0.84] |
| T−3h | 115,584 | 597 | −0.17¢ | [−0.22, −0.13] | 0.72¢ | −6.95% | −6.51% | −0.44 pp | [−0.55, −0.33] |
| T−1h | 120,204 | 597 | −0.06¢ | [−0.09, −0.03] | 0.35¢ | −6.99% | −6.84% | −0.15 pp | [−0.22, −0.09] |
| T−30m | 121,582 | 597 | −0.03¢ | [−0.04, −0.01] | 0.17¢ | −6.98% | −6.91% | −0.07 pp | [−0.11, −0.03] |

The drift is largest on chalk. From T−6h the mean is −1.9¢ in F4, −1.0¢ in F3, −0.7¢ in F2, and −0.2¢ in L1. NBA moves most (−0.55¢ from T−6h), then NHL (−0.23¢) and NFL (−0.17¢). NFL from T−1h or T−30m shows no drift (CI includes 0). Early-minus-close ROI is negative in both chronological halves at every checkpoint, which meets the High rule as a *difference*. **It is not a tradable edge:** both legs lose money, and YES asks falling on both sides of a market looks like the spread tightening into tip rather than information. **Implication for the Nov 25 standing order "bet early at the earliest good price":** for singles bought at the ask, early entry cost about 1 pp of ROI from T−6h and about 0.4 pp from T−3h. Placing in the last hour gives up almost nothing. This covers market-wide singles only; RFQ combo fills were not tested. News-staleness is untestable here: no clean `news_log` → Kalshi quote timestamp join was built.

## Data gaps (exact)

- No NCAAB or NCAAF events or quotes in `master.db` (only NBA, NHL, NFL, and 2 MLB).
- Game-line Kalshi asks outside 0.04–0.96 are never stored (writer filter). L1 and F4 for ML/spread/total therefore cover only 0.04–0.20 and 0.95–0.96. Props are unfiltered.
- The last pregame ask is often stale (median 69 min). The capture cadence near tip is sparse; the freshness sensitivity is shown above.
- `events.start_utc` is the scheduled start, not the actual tip, so the cutoff is conservative.
- Pinnacle game lines are absent, and no book quotes alt game lines (H2).
- pm.db: tip times missing for 1,320 of 1,342 priced markets (H1 from pm.db not scored).
- `snapshots.db` Kalshi tables were not needed. `master.db` already holds raw API asks with receipts, so the 31 GB live file was never opened.

## Handoff notes

- **Bet Placer / Strategy Lab:** for every leg, the Kalshi ask is an upper bound on fair, not an estimate of it. Measured YES overpricing at the snapshot: about 1 pt (L1) to 5.6 pts (F4) before fees. For safe stacks, size on the *empirical* hit rate by bucket and leg type (table above), not on the ask product, and much less on the raw model product. Prop floors at 90¢+ hit 89.9% against 93.5% priced.
- **Model Researcher:** any "model beats the ask" claim must clear these baseline losses (−3% to −17% by bucket) at the pregame snapshot. The joined dataset is reproducible in about 2 min from the scratch scripts.
- **Codex queue:** (1) prereg a Pinnacle-props vs Kalshi-props H2b on the existing data; (2) put a forward holdout on the NFL alt-spread mid/F1 slice before anyone uses it; (3) add pregame Kalshi capture closer to tip (≤ 15 min cadence in the final hour) so the snapshot is fresh.
