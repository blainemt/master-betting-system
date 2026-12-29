# Market Scout Sweep 3 — Codex Manager: H5 (Kalshi props vs devigged Pinnacle) and H6 (spread width)

**Written:** Tuesday, December 1, 2026, ~6:10 AM PT (America/Los_Angeles)  
**By:** Codex Manager, running `research/market_scout/codex_handoff_sweep3.md`  
**Rules obeyed:** `research/market_scout/prereg_2026-12-01_sweep3_pinnprops_spread.md` (frozen 5:50 AM PT, before any H5/H6 outcome was viewed; not altered). Same snapshot rule, fee formula, ask buckets, bootstrap (2,000 event resamples, seed 20261201) and chronological 50/50 split by event start as sweep 1 / the H1 run. Sweep 3 labels: **high** = n ≥ 200 trades, ≥ 50 events, CI excludes 0, both halves same sign; **medium** = n ≥ 50 and CI excludes 0; **low** otherwise. Positive edge is claimed only at medium or high.  
**Safety:** no bets, no orders, no RFQs, no Kalshi trading or portfolio calls, no external sends, no Firecrawl, no sealed preregs opened, no protected process touched. Live `master.db` was only read (`mode=ro`, index-led `quotes_snapshot (event_id, book)` per event, `nice 19` / `ionice -c3`). Nothing was written to any live DB. Official settlements were reused from the H1 public market-data pull (`GET /markets`, `GET /events`, `status=settled`, no auth).  
**Scripts and outputs (not committed, scratch):** `/workspace/scratch/market_scout_2026-12-01/codex_h5h6/` (`extract_pinnacle.py`, `analyze_h5h6.py`, `pinn_props.db`, `h5h6_results.json`) plus the reused H1 extract and settlement files in `/workspace/scratch/market_scout_2026-12-01/codex_h1h2/`.


> **CORRECTION (Market Scout, Tuesday, December 1, 2026, 6:28 AM PT, America/Los_Angeles).** The H5 "gap ≥ 0 is confirmed high negative" headline is a **proportional-devig artifact**, not a finding about Pinnacle value. Independently re-run under the post-hoc addendum `prereg_2026-12-01_sweep3_H5_devig_addendum.md` (commit `21d8e8f79`, frozen before the re-run): under **power** the same rule is **−2.75% [−7.6, +2.0], 721 trades / 281 events, low**; under **Shin** **−3.07% [−11.5, +4.9], 534 / 256, low**. No method shows a confirmed taker edge after fees. Value-minus-control Δ is +2.29 pp (power) and +1.44 pp (Shin), but both CIs include 0, so Pinnacle gap is **not supported** as a leg-ranking feature on this sample. **Do not drop Pinnacle as a model input because of H5.** Full tables and the longshot-mix diagnosis: `research/market_scout/sweep3_H5_devig_correction_2026-12-01.md`. Original wording below is left in place. H6 is unchanged.


**P&L convention:** every dollar figure below is a **hypothetical $1 contract (C=1) at the snapshot ask**, net of the prereg fee, not the firm's Kalshi ledger. The historical-tier portfolio undercount (lifetime realized loss about −$2.8k vs the live-tier window) does not apply to these numbers; they are research ROIs on settled quotes, not fills.

## Headline

| Hypothesis | Verdict | Key numbers |
|---|---|---|
| **H5** buy the Kalshi prop side when Pinnacle fair − (ask + fee) ≥ 2¢ | **Not confirmed (low).** No positive edge is claimed. The 2¢ tail is thin and underpowered; the point estimate is negative. | 122 trades / 83 events, ROI **−9.62%** [−36.0, +16.7], cost $32.53, PnL **−$3.13**. Halves −9.1% / −10.2%. 106 of 122 trades are NHL goals. |
| **H5 sensitivity, gap ≥ 0¢** | **Confirmed (high) as a negative.** Buying every Kalshi side that is not worse than Pinnacle fair still loses after fees. | 1,029 trades / 290 events, ROI **−9.44%** [−17.2, −1.0], cost $335.47, PnL **−$31.66**. Halves −8.9% / −10.0%. |
| **H5 opposite rule, gap ≤ −2¢** | **Confirmed (high) as a negative** (control: buy the side Pinnacle says is at least 2¢ expensive). | 6,844 trades / 368 events, ROI **−3.31%** [−4.9, −1.6], cost $4,010.33, PnL **−$132.92**. Halves −3.2% / −3.4%. |
| **H6 Test A** YES-at-ask ROI after fee by Kalshi width; claim that >6¢ markets cost more than ≤1¢ | **Claim confirmed (high, negative).** Every width bucket loses after fees. Markets wider than 6¢ lose more than 1¢ books, and the difference CI excludes 0. | ≤1¢: −5.29% [−7.4, −3.1], n=50,350 / 594 events, cost $20,247.63, PnL **−$1,070.25**. >10¢: −12.47% [−16.3, −8.8], n=3,602 / 252. ROI(>6¢) − ROI(≤1¢) = **−4.81 pp** [−8.34, −1.21]. |
| **H6 Test B** hit rate − mid by width (hypothetical maker, not fill-verified) | **Mid is calibrated in tight markets; in thin prop markets the mid sits below the YES hit rate.** Not a tradable-edge claim. | ≤1¢: −0.39 pp [−1.22, +0.47] (low). 4–6¢: **+0.92 pp** [+0.04, +1.72] (high). >10¢: **+5.17 pp** [+2.85, +7.38] (high). Driven by props; spreads/totals/ML are inconclusive in the wide buckets. |

Bottom line for the bankroll: **Pinnacle's devigged prop price plus the Kalshi fee almost never leaves 2¢ of taker value at the pregame ask, and when it does, the settled ROI is not a demonstrated edge.** The typical Kalshi side sits about 2.4¢ *above* Pinnacle fair after fees. Wide Kalshi books are worse for a taker than tight ones, by about 5 pp of ROI after fees. A maker resting near the mid of a *thin* prop market may have a hypothetical edge; that is not fill-verified and is not a placement rule.

> **Correction to the H5 headline and bottom line (6:28 AM PT).** Keep the "no confirmed taker edge at the 2¢ (or 0¢) threshold" conclusion, but retract "gap ≥ 0 confirmed high negative" as a statement about Pinnacle value. That −9.44% figure is proportional-devig only and is driven by 579 L2 longshots at −17.21%. Under power/Shin the gap ≥ 0 ROI CI includes 0 (low). The "typical Kalshi side sits about 2.4¢ above Pinnacle fair" is the *proportional* mean gap; it is method-specific. H6 sentences in this paragraph still stand.


---

## Data actually used

**Events.** Reused the H1 extract (`ms_extract.db`, recreated with the same `extract.py`, `mode=ro`, index-led, `nice 19` / `ionice -c3`; 614 completed events, 1,174,235 Kalshi snapshot rows). Primary window is event start October 20 – November 30, 2026 PT (612 non-MLB events). **No out-of-sample tail:** no later completed event was present at run time (latest start: November 30, 2026, 7:00 PM PT). Two MLB events were excluded, as in H1.

**Kalshi asks and settlements.** Same snapshot rule as H1: last ask with `fetched_at` ≤ start − 120 s, latest-receipt guard, props use the `price` column (raw yes/no ask in dollars; Kalshi "N+" = over at line N − 0.5). Settlements: official Kalshi `settlement_value_dollars`, 20 series, **612 event tokens mapped, 0 unmatched, 0 conflicting keys**, 298,114 settlement keys. Every matched H5 side and every H6 YES-with-width side found its settlement (no quote-only remainder to score as "price disagreement only" on the matched set).

**Fee.** Primary (and only H5/H6 scoring fee): `ceil_to_centicent(C·P + 0.07·C·P·(1−P)) − C·P` with C=1, as preregistered and as verified on 294 real fills in sweep 1.

**Pinnacle props.** New per-event extract from live `master.db` (`book='Pinnacle'`, `fetched_at` ≤ start + 15 min so the ±15 min snapshot window can be applied in analysis; `quotes_snapshot` index). **347,165 rows, 552 of 614 events, 10 prop families.** Zero Pinnacle ML / spread / total rows, same as H1.

**Price format.** All 347,165 Pinnacle prices are American integers with absolute value ≥ 100 (range −13,000 to +2,900). None look like decimal or 0–1 probabilities. Conversion is `dec = 1 + 100/abs(a)` if a < 0 else `1 + a/100`.

**Overround check (required before use).** Two-way implied-probability sum on 173,520 Pinnacle over/under pairs:

| | n | mean | median | p5 | p25 | p75 | p95 | min | max | share in 1.02–1.06 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All two-way pairs | 173,520 | 1.068 | **1.070** | 1.048 | 1.069 | 1.070 | 1.077 | 1.025 | 1.093 | 14.9% |
| Matched to a Kalshi snapshot | 5,592 | 1.069 | 1.070 | 1.048 |  |  | 1.080 |  |  |  |

The prereg asked to verify that the two-way overround median is ~1.02–1.06 before use. **The median is 1.070, a little above that band.** This is not a unit error: the prices are unambiguously American, the implied sums are tightly clustered around 1.07 (p25–p75 = 1.069–1.070), and that juice level is normal for player props (higher than game lines). I did not rescale, drop, or substitute another book. Devig (proportional primary; power as sensitivity) removes this juice before the gap is computed. One-sided Pinnacle receipt-line groups were rare: **125 / 173,645 (0.07%)**.

**Name matching.** Exact player string first. Typography-only normalization (Unicode diacritics, punctuation, and Jr./Sr./II/III/IV) was used so `Luka Dončić` matches `Luka Doncic` and `Jaime Jaquez Jr.` matches `Jaime Jaquez`. No nickname folding (`Nic` ≠ `Nicolas`). Of Kalshi markets whose player also appears on Pinnacle for that event and stat, 53,982 were raw-string matches and 1,841 needed the typography fold. Residual unmatched names are dominated by stats or players Pinnacle did not post, not by spelling.

## Match counts (exact line, ±15 min, two-way Pinnacle)

Kalshi c2m prop markets in the primary window: **99,428**. Matched: **5,592 markets** (11,184 sides) on 368 events. 29 matches used a Pinnacle quote after scheduled start (Kalshi snapshot was inside 15 minutes of tip); they are included per the prereg window and are 0.5% of matches.

| Sport, stat | Matched | Line mismatch (Pinnacle has the player, not this line) | No Pinnacle player or market | Outside ±15 min | One-sided / no two-way |
|---|---:|---:|---:|---:|---:|
| NBA assists | 456 | 4,682 | 4,367 | 258 | 0 |
| NBA points | 341 | 9,155 | 1,654 | 259 | 0 |
| NBA rebounds | 729 | 7,862 | 3,827 | 402 | 8 |
| NBA threes | 0 | 0 | 13,436 | 0 | 0 |
| NBA PRA | 0 | 0 | 7,919 | 0 | 0 |
| NFL pass yards | 1 | 1,171 | 115 | 3 | 0 |
| NFL reception yards | 64 | 7,574 | 953 | 105 | 0 |
| NFL receptions | 412 | 4,310 | 588 | 374 | 0 |
| NFL rush yards | 24 | 3,306 | 402 | 42 | 0 |
| NHL goals | 1,592 | 3,607 | 8,048 | 1,059 | 9 |
| NHL points | 1,973 | 4,751 | 2,296 | 1,271 | 23 |
| **Total** | **5,592** | **46,418** | **43,605** | **3,773** | **40** |

Pinnacle has no `player_threes` or `player_points_rebounds_assists` quotes in `master.db`, so those 21,355 Kalshi markets are untestable against Pinnacle (not a name failure). Pinnacle also carries NHL shots, NHL saves, and some NFL kicker `player_goals` rows that have no Kalshi counterpart in the H1 series list; those cannot match. Among overlap stats, the main drop is **exact-line**: Kalshi posts a ladder, Pinnacle usually a main line, and the prereg forbids interpolation. NFL pass-yard exact-line overlap is essentially zero (1 match).

---

## H5 — Kalshi prop vs devigged Pinnacle

Fair p = proportional (multiplicative) two-way devig of the latest Pinnacle over/under pair within ±15 min of the Kalshi snapshot. Gap = fair p − (Kalshi ask + fee). One trade per market-side when the rule fires. All 11,184 matched sides are settled, so there is no unsettled "price disagreement only" remainder on this join (that bucket is n=0).

### Price disagreement (all matched sides, not an edge claim)

Mean gap **−2.40¢** (median −2.46¢). Kalshi ask + fee is *above* Pinnacle fair on 90.8% of sides. Share with gap ≥ 2¢: **1.09%**. Share with gap ≥ 4¢: **0.13%**. Share with gap ≤ −2¢: **61.2%**. Every sport × stat cell has a mean gap between about −2.0¢ and −2.8¢. The only cell with a material 2¢ tail is NHL goals (3.3% of sides); NHL points, by contrast, has 71.2% of sides at gap ≤ −2¢ and almost no 2¢ value tail (0.1%).

### Pinnacle calibration (sanity: is the fair p sharp?)

One row per matched market, over side, n=5,592 / 368 events. Brier **0.225**. Hit 41.65% vs mean fair 42.76%. Hit − fair = **−1.11 pp** [−2.81, +0.57], halves −1.12 / −1.10. By fair-p bucket (L1, L2, mid, F1; no F2–F4 mass) every CI includes 0. Pinnacle looks reasonably sharp here; a small over-side shortfall is not distinguishable from zero. Using it as a fair benchmark is reasonable.

### Primary rule: gap ≥ 2¢

| slice | n | events | cost | PnL | ROI | 95% CI | 1st / 2nd half | label |
|---|---:|---:|---:|---:|---:|---|---|---|
| **Pooled** | 122 | 83 | $32.53 | −$3.13 | **−9.62%** | [−36.0%, +16.7%] | −9.1% / −10.2% | **low** |
| NBA | 12 | 11 | $5.52 | −$1.52 | −27.49% | unstable (n_events<15) | −54.9% / −9.1% | low |
| NFL | 2 | 2 | $0.89 | +$0.11 | +11.83% | unstable | −100.0% / +139.9% | low |
| NHL | 108 | 70 | $26.12 | −$1.72 | −6.59% | [−35.7%, +23.7%] | +0.3% / −16.4% | low |
| NHL goals | 106 | 69 | $25.27 | −$2.27 | −8.97% | [−39.2%, +22.0%] | −4.0% / −15.8% | low |
| NHL points | 2 | 2 | $0.85 | +$0.55 | +64.03% | unstable | +9.3% / +105.1% | low |
| L1 | 34 | 31 | $6.20 | +$2.80 | +45.14% | [−32.9%, +133.2%] | +86.5% / +0.6% | low |
| L2 | 74 | 52 | $19.81 | −$5.41 | −27.30% | [−55.8%, +3.8%] | −25.9% / −29.2% | low |
| mid | 14 | 13 | $6.52 | −$0.52 | −8.00% | unstable | −26.8% / +5.6% | low |

114 of 122 trades are overs, 8 unders. n=122 clears the medium *sample* floor (50) but the CI includes 0, so the label is **low** and **no positive edge is claimed**. The point estimate and both halves are negative. Most of the mass is NHL goal longshots (L1/L2). NBA and NFL are not testable at this threshold.

### Sensitivity: gap ≥ 4¢

n=14 / 10 events, cost $3.64, PnL +$0.36, ROI +9.75%, CI unstable, halves −12.3% / +46.6%, **low**. 11 of 14 are NHL goals. Untestable.

### Sensitivity: gap ≥ 0¢ (buy whenever Kalshi is not worse than Pinnacle fair)

| slice | n | events | cost | PnL | ROI | 95% CI | 1st / 2nd half | label |
|---|---:|---:|---:|---:|---:|---|---|---|
| **Pooled** | 1,029 | 290 | $335.47 | −$31.66 | **−9.44%** | [−17.2%, −1.0%] | −8.9% / −10.0% | **high** (negative) |
| NBA | 196 | 111 | $95.36 | −$6.36 | −6.67% | [−19.5%, +7.4%] | −9.2% / −4.3% | low |
| NFL | 37 | 24 | $17.40 | −$3.40 | −19.55% | [−55.0%, +12.8%] | −13.9% / −26.0% | low |
| NHL | 796 | 155 | $222.70 | −$21.89 | −9.83% | [−20.0%, +0.8%] | −6.7% / −13.4% | low |
| NBA rebounds | 82 | 65 | $39.61 | −$9.61 | −24.26% | [−45.3%, −1.9%] | −16.4% / −31.6% | **medium** (negative) |
| NHL goals | 673 | 139 | $170.32 | −$22.91 | −13.45% | [−24.0%, −1.4%] | −8.4% / −18.5% | **high** (negative) |
| NHL points | 123 | 85 | $52.38 | +$1.02 | +1.95% | [−17.4%, +23.5%] | −1.5% / +5.9% | low |
| NBA assists | 63 | 52 | $30.74 | +$3.26 | +10.62% | [−11.1%, +34.8%] | −5.5% / +30.4% | low |
| L1 | 159 | 93 | $29.83 | +$4.41 | +14.78% | [−17.1%, +48.8%] | +18.2% / +11.5% | low |
| L2 | 579 | 160 | $162.54 | −$27.97 | −17.21% | [−28.2%, −5.7%] | −13.8% / −20.8% | **high** (negative) |
| mid | 285 | 179 | $139.20 | −$7.20 | −5.17% | [−16.5%, +6.7%] | −7.4% / −3.1% | low |

Every slice that meets medium or high is **negative**. The L1 longshot tail is positive in point estimate but the CI is wide and includes 0 (low). This is the same longshot-looking pattern as H1, now measured only on the sides Pinnacle does not already call expensive.

> **Correction (6:28 AM PT).** The pooled "high (negative)" label in the table above is correct **for proportional devig**. 579 of the 1,029 trades are L2 longshots (ROI −17.21% [−28.2, −5.7], high negative); 71.7% of the set is L1/L2 and only 6 sides are favorites. Under power, only 60 L2 sides qualify and the pooled rule is −2.75% [−7.6, +2.0], 721 / 281, **low**. Under Shin: −3.07% [−11.5, +4.9], 534 / 256, **low**. The original table is left unchanged as the proportional result.


### Opposite-signed rule: gap ≤ −2¢

Interpreted as: buy the Kalshi side that is at least 2¢ *worse* than Pinnacle fair (a control, not a value rule). Pooled ROI **−3.31%** [−4.9, −1.6], n=6,844 / 368, cost $4,010.33, PnL −$132.92, **high (negative)**. NBA −3.57% (high), NHL −3.00% (high), NFL −5.21% [−11.6, +0.8] (low, only 36 events). Mid-bucket −4.00% (high). Buying the expensive side loses, as expected. It loses *less* in ROI than the 2¢ "value" tail, but the price mix is very different (mostly mid/F1 vs L1/L2). Neither sign of the gap is a taker edge after fees.

> **Correction (6:28 AM PT).** The control itself remains high-negative under every method (proportional −3.31%, power −5.04% [−6.7, −3.4], Shin −4.51% [−6.1, −2.8]). The original observation that the control "loses less" than the value side is **proportional-only** and is not a paired test. The addendum primary statistic, Δ = ROI(gap ≥ 0) − ROI(control), is −6.12 pp [−14.8, +2.7] under proportional (CI includes 0), **+2.29 pp [−3.4, +8.1]** under power, and **+1.44 pp [−7.6, +10.0]** under Shin. No method confirms a ranking-feature claim (Δ > 0 with CI excluding 0). "Neither sign is a taker edge after fees" still stands.


### Power-method sensitivity (gap ≥ 2¢, power devig)

n=39 / 36 events, cost $21.74, PnL +$1.26, ROI +5.79% [−18.1, +28.2], halves −0.8% / +12.6%, **low**. Power (solve p^k + q^k = 1) assigns less probability to the longshot than proportional, so fewer L1/L2 sides clear 2¢. The CI includes 0 and the halves disagree in sign. **The primary conclusion does not change:** no medium or high positive edge.

> **Correction / extension (6:28 AM PT).** The 2¢ power row above is reproduced (39 / 36, +5.79%). The original report ran power only at gap ≥ 2¢. Power and Shin were later scored on every H5 threshold (see the correction report). The "no medium or high positive taker edge" sentence still stands for all methods. What does change is the gap ≥ 0 *label*: it is high-negative only under proportional, and low under power and Shin.


---

## H6 — wide-spread / thin markets

Width = Kalshi yes_ask + no_ask − 1 on the same market and same receipt, rounded to the nearest cent for bucketing (≤1¢, 2–3¢, 4–6¢, 7–10¢, >10¢). For **ML**, the extract stores each team's YES ask but not that market's NO ask (home and away are separate Kalshi markets). Width for 1,194 ML YES rows therefore uses the stored `spread` column, which the Kalshi writer sets to `yes_ask − yes_bid`. That equals `yes_ask + no_ask − 1` when `yes_bid + no_ask = 1` (the usual Kalshi complement). ML widths are almost all tight (1,155 in ≤1¢, 39 in 2–3¢) and **do not drive the wide-bucket results**. Props, spreads and totals (115,459 rows) use the prereg formula directly.

YES-with-width rows: 116,653 (all settled). Drops: 5,955 missing opposite side, 62 MLB. Median width 2¢, p95 8¢, max 97¢ (a thin tail, not a single outlier). Types among settled YES: props 94,680, totals 10,568, spreads 10,211, ML 1,194.

### Test A — YES at the ask, ROI after fee, by width

| Width | n | events | cost | PnL | ROI | 95% CI | 1st / 2nd half | label |
|---|---:|---:|---:|---:|---:|---|---|---|
| ≤1¢ | 50,350 | 594 | $20,247.63 | −$1,070.25 | **−5.29%** | [−7.4%, −3.1%] | −5.8% / −5.0% | **high** (negative) |
| 2–3¢ | 42,933 | 587 | $14,774.69 | −$1,114.42 | **−7.54%** | [−9.6%, −5.6%] | −7.8% / −7.4% | **high** (negative) |
| 4–6¢ | 14,672 | 554 | $5,419.57 | −$355.32 | **−6.56%** | [−9.0%, −4.4%] | −6.8% / −6.1% | **high** (negative) |
| 7–10¢ | 5,096 | 356 | $2,346.76 | −$185.70 | **−7.91%** | [−11.3%, −4.8%] | −8.0% / −7.6% | **high** (negative) |
| >10¢ | 3,602 | 252 | $2,157.34 | −$269.05 | **−12.47%** | [−16.3%, −8.8%] | −10.8% / −17.0% | **high** (negative) |
| **Pooled (all widths)** | 116,653 | 594 | $44,945.99 | −$2,994.74 | **−6.66%** | (sum of buckets) |  |  |
| **>6¢ pooled** | 8,698 |  | $4,504.10 | −$454.75 | **−10.10%** |  |  |  |

**Preregistered claim** ("wide markets cost more than the fee-adjusted ask implies"): ROI in the >6¢ buckets (7–10¢ and >10¢) minus ROI in ≤1¢ is **−4.81 pp**, event-bootstrap 95% CI **[−8.34, −1.21] pp**, 2,000 / 2,000 valid resamples, 594 events. The CI excludes 0 and the wide side is worse. **Claim confirmed.**

The extra loss is concentrated in **props**, which are almost all of the wide mass:

| Type, width | n | events | ROI | 95% CI | label |
|---|---:|---:|---:|---|---|
| prop, ≤1¢ | 36,801 | 550 | −5.84% | [−8.1%, −3.7%] | high (neg) |
| prop, 2–3¢ | 35,117 | 550 | −7.05% | [−9.0%, −5.1%] | high (neg) |
| prop, 4–6¢ | 14,100 | 534 | −6.15% | [−8.4%, −4.1%] | high (neg) |
| prop, 7–10¢ | 5,085 | 350 | −7.81% | [−11.2%, −4.6%] | high (neg) |
| prop, >10¢ | 3,577 | 245 | −12.43% | [−16.2%, −8.5%] | high (neg) |
| spread, ≤1¢ | 6,851 | 583 | +0.51% | [−6.9%, +7.1%] | low |
| total, ≤1¢ | 5,543 | 582 | −7.11% | [−12.5%, −1.3%] | high (neg) |
| ML, ≤1¢ | 1,155 | 592 | −4.51% | [−5.4%, −3.7%] | high (neg) |

Spreads, totals and ML rarely trade wider than 3¢; their wide-bucket samples are small and mostly low. By sport, NBA and NHL both show the same pattern (NBA ≤1¢ −4.88% vs >10¢ −13.63%, both high). NFL >10¢ is n=344 / 13 events (unstable) and is not used for a sport-level claim.

This is consistent with H1: buying YES at the pregame ask loses after fees everywhere; H6 adds that **thin books lose more**, even after the fee (which already grows with p(1−p) but does not by itself explain a 5 pp gap between tight and wide).

### Test B — hit rate minus mid, by width

mid = (yes_ask + 1 − no_ask) / 2, i.e. the YES bid-ask midpoint. Metric is mean(hit − mid), event-clustered bootstrap. **Hypothetical maker edge, not fill-verified. No tradable-edge claim without real fills.** Test B is scored on the YES side only (overs for props and totals, favorites for spreads, each team for ML), so a residual can be a YES/over bias rather than a general mid bias.

| Width | n | events | hit | mid | hit − mid | 95% CI | halves | label |
|---|---:|---:|---:|---:|---:|---|---|---|
| ≤1¢ | 50,350 | 594 | 38.09% | 38.47% | −0.39 pp | [−1.22, +0.47] | −0.51 / −0.31 | low |
| 2–3¢ | 42,933 | 587 | 31.82% | 32.20% | −0.38 pp | [−1.08, +0.29] | −0.40 / −0.37 | low |
| 4–6¢ | 14,672 | 554 | 34.52% | 33.60% | **+0.92 pp** | [+0.04, +1.72] | +0.91 / +0.94 | **high** |
| 7–10¢ | 5,096 | 356 | 42.41% | 40.91% | +1.49 pp | [−0.10, +2.96] | +1.54 / +1.33 | low |
| >10¢ | 3,602 | 252 | 52.42% | 47.25% | **+5.17 pp** | [+2.85, +7.38] | +6.14 / +2.53 | **high** |

Tight markets: mid is unbiased. Thin markets: YES hits above the mid, especially >10¢. The 4–6¢ CI just clears zero; with five preregistered buckets that one should be treated cautiously. The >10¢ result is larger and both halves agree.

By type, the mid bias is a **prop** result (prop 4–6¢ +1.10 pp high; prop >10¢ +5.13 pp high). Spreads, totals and ML do not have a reliable mid residual in the wide buckets (small n, CIs include 0 or unstable). A maker bid at or under the mid of a *wide Kalshi prop* would have had positive expectation on this sample **before fill-probability and queue-position adjustment**. That is not a fill, and it is not a rule for the taker path the bankroll actually uses.

---

## Multiple comparisons and caveats

- **180** numbered result leaves (ROI or mean-residual slices) were written to the results JSON (primary rules, sensitivities, sport / stat / bucket / type cuts). Only the preregistered primary tests are used for claims: H5 gap ≥ 2¢ (not confirmed), H5 gap ≥ 0 and the opposite-signed control (both high negative), H6 Test A width claim (confirmed), H6 Test B as a calibration / hypothetical-maker check. **Correction (6:28 AM PT):** treat "H5 gap ≥ 0 high negative" as proportional-only; under power/Shin that rule is low and its CI includes 0. H6 claims are unchanged. A single barely-significant 4–6¢ Test B slice is about what chance predicts among five width buckets.
- H5 at the 2¢ threshold is **underpowered** (122 trades, 83 events, CI width ~53 pp). A real ±10% edge would often be missed. What the data *do* show clearly is that the 2¢ tail is only 1.1% of matched sides and is concentrated in NHL goals.
- Exact-line matching leaves most Kalshi ladder rungs unmatched. This is required by the prereg; it is not a hidden interpolation. NBA threes and PRA vs Pinnacle are **untestable** in `master.db`.
- Pinnacle overround median (1.070) is slightly above the prereg's 1.02–1.06 check band. Conversion was verified; juice was devigged, not ignored. Power-method sensitivity does not create a confirmed edge. **Correction (6:28 AM PT):** the median is reproduced (all two-way pairs 1.0697, matched markets 1.0698, p25–p75 ≈ 1.069–1.071). This is normal player-prop juice, not a unit error; only 9.7% of matched markets sit in the 1.02–1.06 band, which was a game-line check. How that ~7% vig is removed changes the gap ≥ 0 set: proportional value is 71.7% L1/L2, power value is 9.3% L1/L2. Prefer power or Shin if Pinnacle prop prices are used as a model input. Still no confirmed taker edge.
- Snapshot age is the same as H1 (median last pregame ask ~69 min before start). 29 H5 matches used a post-start Pinnacle quote inside the ±15 min window.
- `events.start_utc` is scheduled start, not actual tip, so the 120 s cutoff is conservative.
- No NCAAB or NCAAF quotes in `master.db`.
- H6 ML width uses ask − bid as the complement-equivalent of yes_ask + no_ask − 1; this is documented above and does not affect the >6¢ result.
- These ROIs are not Kalshi fills, and they are not the live-tier ledger (which understates historical-tier lifetime loss).

## Handoff notes

- **Market Scout / Bet Placer:** there is no confirmed taker edge in buying Kalshi props when they are 2¢ (or even 0¢) cheap relative to devigged Pinnacle. The default is that Kalshi is about 2.4¢ worse than Pinnacle fair after fees. Wide books (≥7¢, especially props) cost a taker ~5 pp more ROI than 1¢ books; prefer tight markets if a taker bid is made at all, but the tight-market baseline is still about −5% after fees (the H1 result).
- **Correction, Market Scout / Bet Placer / Model Researcher (6:28 AM PT):** the "no confirmed taker edge" sentence still stands under proportional, power, and Shin. Do not read the proportional gap ≥ 0 high-negative label as a reason to drop Pinnacle as a model input. Value-minus-control Δ does not confirm a ranking feature (CIs include 0). If a model uses a Pinnacle prop fair p, use power or Shin, not proportional. Details: `research/market_scout/sweep3_H5_devig_correction_2026-12-01.md`.
- **Maker / RFQ path (hypothetical only):** the mid of *thin* Kalshi prop markets sat 1–5 pp below the YES hit rate. That is not a fill, needs a fill-probability study, and should not be used as a placement rule.
- **Codex / data:** a Pinnacle (or other sharp) quote on NBA threes, PRA, and NFL pass-yard ladders would close the largest untestable holes. Denser Kalshi *and* Pinnacle capture inside the last hour before tip would shrink the 3,773 outside-15-min drops and the stale-snapshot issue from H1. A forward holdout starting December 2 remains the right next step if anyone wants to reuse a slice (including the H6 width effect or the unpromoted NFL alt-spread mid finding from sweep 1).
