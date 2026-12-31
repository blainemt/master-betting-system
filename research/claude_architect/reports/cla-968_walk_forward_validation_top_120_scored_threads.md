# CLA-968 — Walk-Forward Validation: "Top 120 scored threads" (pass 4)

Chief Quant & Pre-Live Auditor (Claude) · written 2026-12-30, 07:36–08:00 AM PT · research only, $0 at risk, no production file touched

Reference input: `research/discovery/reddit_alpha/catalog.md`, section "Top 120 scored threads", lines 692–816 as read at 07:41 AM PT (file regenerated 07:34 AM PT the same day).

## Executive summary

1. **Verdict: rejected again as a source of leg-accuracy rules. 319 looks, 0 promoted.** No stake, gate, selection or production change is proposed.
2. **The table itself changed.** 42 of its 120 rows are new since the Dec 27 snapshot. Only 13 of the 42 map to a leg, and 12 of those 13 repeat claims this repo has already tested.
3. **Track-record confidence ("my record is real at 88% confidence") has no forward value.** On four panels, three of them new to this chain (53,514 flag-eligible legs, up to 184 dates), cells that cleared 88% confidence had beaten their price by 1.7 to 3.2 pp before the flag and by **+0.02 pp (SE 0.36) after it** at 90c+. Raising the bar to 99% makes it slightly worse, not better.
4. **"Proven losers" keep a fraction of their shortfall, not enough to act on.** Cells flagged bad run −0.80 pp (SE 0.44, z −1.8) after the flag at 90c+. On placed legs the flag only rediscovers the YES-floor-under-96c leak, and it arrives after 220 protected floors have already been placed.
5. **The agreement gate fails with a second estimator that is not the leg's own price.** On prop ladders, legs the ladder disagrees with hit 1.1 pp *above* their mid; vetoing them worsens Brier.
6. **A new thread's claim, "bigger claimed edges underperform", holds in its strongest form on our legs:** the share of our model's claimed edge over the mid that shows up in results is −0.02 (SE 0.06). This supports the price anchor already in force.
7. **The table's only NHL thread (goalie-pull timing) cannot move a tail-total leg:** the stable between-team difference is 3.5 seconds, worth +0.14 pp on P(total ≥ 10).
8. Protected floors, NO ceilings, tail boosters and 16-leg slips are unchanged by anything here. One reporting rule is tightened, a telemetry-only shadow layer was built and executed, and four sealed forward tests are registered.

---

## 0. Verdict table

| # | Item | Source thread | Test in this pass | Result | Verdict |
|---|---|---|---|---|---|
| 1 | The table as a signal source | all 120 | Drift since Dec 27; labels for 42 new rows | 46 of 120 rows map to a leg (was 42); 1 new claim was untested, and it is null (item 5) | **Reject** as a signal source; keep as an index |
| 2 | Track-record confidence gate | `1tc3o7h` (rank 5) | Walk-forward on tracker, period, MLB strikeout and placed panels | "Proven winner" cells: +0.02 pp ± 0.36 after the flag at 90c+; "proven loser" cells: −0.80 ± 0.44 | **Reject** as promotion evidence and as a veto. Family closed |
| 3 | Agreement gate, independent second estimator | `1r21vru` (rank 1) | Leave-one-out ladder value against own mid, 16 configurations | Period markets: disagree legs −0.9 pp ± 1.0, gone on tight quotes. Prop ladders: disagree legs +1.1 ± 1.8 | **Reject** (reopening condition of CLA-202 section 9 tested and failed) |
| 4 | "Bigger claimed edges underperform" | `1tn8ydm` (new, rank 105) | Model-minus-mid buckets, 29,708 tracker legs | Realized share of claimed edge −0.017 ± 0.061 | **Confirms the rule in force** (mid is the leg probability); no new rule |
| 5 | Goalie-pull timing | `kzbz6o` (new, rank 96) | Variance bound and as-of regression, 600 NHL games | True team spread 3.5 s; slope z −0.12 | **Reject** as a tail-total booster filter |
| 6 | "77% accuracy" game model | `10ewy7l` (new, rank 68) | Accuracy against coverage from closing prices | Picking NBA favourites of 6.5+ points gives 77% with no model | **Benchmark only**; accuracy without a price benchmark carries no information |
| 7 | Resampling rule for our own audits | `1tc3o7h` | Leg-level against date-block confidence by history length | Under 30 dates the date-block bootstrap flags twice as many legs as the leg-level one | **Adopt** (reporting only): use the larger of the two errors |

Standing rules are untouched: Protected Picks stays enabled on every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, a capped ceiling rung is replaced by a different player and never by a tighter rung, and the research-only hold stays in force.

Evidence tags: **[M]** measured in this run · **[R]** from an earlier report or its saved extract · **[C]** a claim made in a thread, not verified · **[H]** my judgment.

---

## 1. What this pass adds

Earlier reports in this chain: CLA-202 (walk-forward, Dec 27), CLA-292 (prototype), CLA-390 (leg rules), CLA-481 (post-mortem), CLA-573 (cross-sport), CLA-666 (live and sharp). I read CLA-202's verdict, census, row ledger, promotion criteria and caveats (not its section 4 tables line by line), and the others only through their saved file lists and summary notes.

CLA-202 tested four claims on 23 days of tracker legs with `jq` only, and left three things open: a longer test of the track-record gate, an agreement gate with an estimator not tied to the leg's own price, and a forward check of the table's ranking. This pass does all three and adds two claims from rows that entered the table after Dec 27.

| What is new | Detail |
|---|---|
| Tooling | Python ran in this session, so every number below comes from executed scripts saved in `CLA-968_scripts/`. The walk-forward was run twice and produced byte-identical output |
| Panels | `CLA-952_scripts/u_all.jsonl` (64,282 legs at mid 0.80+): tracker universe Dec 3–26, **period markets Nov 6–Dec 26, MLB strikeout ladders Mar 25–Sep 27, placed legs Dec 1–26**. The last three are new to this chain |
| Second estimator | Leave-one-out ladder values from `CLA-957_scripts/lf957.jsonl` (period) and `lk957.jsonl` (tracker props and lines) |
| New raw data | 600 NHL play-by-play files (2026-27, through Dec 22); the 8,162-post harvest store |

**Holdout.** No result for a game dated 2026-12-27 or later was read. Every script filters on the game date, and the shadow module raises an error on a sealed history row. No database, `-wal`/`-shm` file or parquet file was opened; no network call, order, RFQ or git command was made.

**Terms.** *Gap* is hit rate minus the mean tight mid, in percentage points (pp). For placed legs no mid is on file, so the ask stands in and gaps there are against the ask. *SE* is the standard error clustered by game date. *z* is gap divided by SE. The promotion bar for anything touching bets is a forward z of 3.0.

---

## 2. The table moved: 42 of 120 rows replaced

Compared with the snapshot CLA-292 saved on Dec 27 (`CLA-292_scripts/catalog_top120_snapshot.md`) [M]:

- **42 rows are new; the 42 dropped rows are exactly the old ranks 79–120.** No surviving row's score changed; 59 survivors changed rank (largest shift 41 places).
- The dropped rows include 9 that mapped to a leg, among them three of the six closing-line-value threads behind CLA-202's shadow item (old ranks 95, 103, 108).
- 31 of the 42 new rows came from a web-search discovery path (`sources: firecrawl_search`) and carry no post date; the other 11 are older posts from backfill sources. **All 42 have zero captured comments** and 32 show zero upvotes, so a rebuttal in the comments would be invisible, as it was not for row 1.
- 16 of the 42 come from subreddits outside sport and betting (r/Trading, r/quant, r/webdev, r/statistics, r/meteorology, r/opensource, an Indian equities forum and others). Two of those 16 map to a leg.
- Three rows (ranks 37, 45, 56) are probable crossposts of rank 33: adjacent post ids, near-identical titles. I did not compare their text.

My labels for the 42 new rows [H]:

| Label | n | Ranks |
|---|---|---|
| Maps to a leg, claim already tested here | 12 | 20, 32, 33, 60, 62, 63, 68, 82, 100, 102, 105, 112 |
| Maps to a leg, untested before this pass | 1 | 96 (goalie pull; tested in section 6) |
| Tool, data package, question or picks post | 18 | 34, 43, 46, 53, 54, 61, 69, 84–88, 90, 93, 94, 106, 110, 120 |
| Crosspost of another row | 3 | 37, 45, 56 |
| Excluded sport (soccer) | 2 | 55, 95 |
| Crypto market or off topic | 6 | 38, 47, 70, 83, 101, 104 |

Composition now, using CLA-202's labels for the 78 survivors: 33 survivors plus 13 new rows map to a leg, **46 of 120 (38%, was 35%)**. The table has its first NHL thread (rank 96) and its first college-basketball model thread (rank 32).

Where the 12 already-tested claims point [R]:

| New rank : id | Claim [C] | Earlier result |
|---|---|---|
| 33 : `1sdpaf1` | Favourite–longshot bias strategy on 59,000 markets | Mid calibrated in all 20 price bands on two panels (CLA-961) |
| 82 : `1rodanx` | Kalshi liquidity providers earn like underwriters | Taker return negative in all 32 side-by-band cells (CLA-961) |
| 105 : `1tn8ydm` | Bigger claimed edges underperform | Tested again in section 5; confirmed |
| 20, 32, 68, 102 | Calibrated NBA model, March Madness model, 77% game model, "+EV layer" on props | Model gap against the mid is null (CLA-794, CLA-950); section 7 |
| 60, 63 | Fastball speed over spin | Velocity family rejected (CLA-935) |
| 100 : `1w1u641` | Live totals in bullpen innings | Same claim as old row 32; null (CLA-168) |
| 62, 112 | Validation metrics; lessons from 1,247 bets | Covered by the closing-line-first audit item of CLA-202 |

**Ranking check.** CLA-202 said its alternative "leg-relevance" score should be judged on 100 or more newly labelled rows, labelled by someone who has not seen the score. There are 42 new rows and I labelled them, so that criterion cannot be scored. One fact in its direction: a plain "six-sport or betting subreddit" filter would have removed 14 non-mappable new rows at the cost of 2 mappable ones.

---

## 3. Test 1 — track-record confidence gate, walk-forward on four panels

**Claim [C].** Thread `1tc3o7h`: a bootstrap of 421 picks gives 88% confidence that the record is real. The betting analogue: trust (or avoid) a class of legs once its own record clears a confidence bar. CLA-202 found the idea failed on 96 cell-folds over 23 days. This is the long test.

### 3.1 Design (fixed before any outcome table was produced)

| Element | Definition |
|---|---|
| Cell | class × price band; class is the panel's own (for example `nba/yes_floor`, `nba/SPREAD/N`, `mlb/K/ceil`, `plc/PROT_YES`); bands 80–85, 85–90, 90–93, 93–95, 95–97, 97+ on the mid in tenths of a cent |
| Evidence | every leg of the cell on strictly earlier dates of the same panel (expanding window) |
| Eligible | at least 60 earlier legs on at least 5 earlier dates |
| Leg-level confidence | P(mean of hit − mid > 0) treating legs as independent (what the thread did) |
| Date-block confidence | the same from a bootstrap that resamples whole dates (300 draws) |
| Flags | GOOD at confidence ≥ 0.88, BAD at ≤ 0.12, otherwise NEUTRAL; INSUFF when not eligible |
| Scoring | gap after the flag, SE clustered by date; Brier of the mid against a record-adjusted probability (mid plus the cell's prior gap shrunk by 200 pseudo-legs) |

Primary tables use the date-block flag. Section 3.4 uses the stricter "both agree" flag.

### 3.2 Forward results by flag [M]

"Prior gap" is the cell's record at the time of the flag, weighted by test legs. "After" is what those legs then did.

**All legs at mid 0.80+**

| Panel (dates) | Flag | Legs | Cells | Hit | Mid | Prior gap | Gap after ± SE | z | Brier change ×10⁴ |
|---|---|---|---|---|---|---|---|---|---|
| Tracker (22) | GOOD | 3,694 | 18 | 90.74% | 90.32% | +2.33 | +0.42 ± 0.50 | 0.8 | +0.23 |
| | BAD | 1,737 | 9 | 87.45% | 86.91% | −2.87 | +0.54 ± 0.43 | 1.3 | +6.00 |
| | NEUTRAL | 9,144 | 33 | 89.10% | 89.23% | −0.08 | −0.13 ± 0.38 | −0.4 | — |
| Period (49) | GOOD | 3,477 | 17 | 88.50% | 88.60% | +3.05 | −0.10 ± 0.74 | −0.1 | +3.48 |
| | BAD | 6,121 | 13 | 90.85% | 91.35% | −2.57 | −0.50 ± 0.50 | −1.0 | +1.33 |
| | NEUTRAL | 15,436 | 27 | 87.70% | 87.60% | +0.14 | +0.09 ± 0.43 | 0.2 | — |
| MLB strikeouts (184) | GOOD | 1,228 | 5 | 89.41% | 89.25% | +2.70 | +0.16 ± 0.91 | 0.2 | +2.42 |
| | BAD | 2,113 | 5 | 86.65% | 87.67% | −1.68 | −1.02 ± 0.91 | −1.1 | −0.13 |
| | NEUTRAL | 8,509 | 10 | 88.73% | 89.21% | −0.20 | −0.48 ± 0.35 | −1.4 | — |
| Placed (17) | GOOD | 738 | 4 | 88.48% | 89.45% | +2.46 | −0.96 ± 1.46 | −0.7 | +4.71 |
| | BAD | 201 | 4 | 84.08% | 87.90% | −5.40 | −3.82 ± 2.32 | −1.7 | −9.60 |
| | NEUTRAL | 1,116 | 7 | 91.22% | 88.99% | −0.23 | +2.23 ± 0.66 | 3.4 | — |

A positive Brier change means the record adjustment made the forecast worse. It is worse in 6 of 8 flagged rows.

**Legs at mid 0.90+**

| Panel | Flag | Legs | Cells | Hit | Mid | Prior gap | Gap after ± SE | z | Brier change ×10⁴ |
|---|---|---|---|---|---|---|---|---|---|
| Tracker | GOOD | 1,573 | 12 | 95.30% | 95.51% | +1.65 | −0.21 ± 0.50 | −0.4 | +1.49 |
| | BAD | 533 | 6 | 94.18% | 93.47% | −3.12 | +0.72 ± 1.08 | 0.7 | +5.46 |
| Period | GOOD | 1,180 | 8 | 94.07% | 93.56% | +2.81 | +0.51 ± 0.66 | 0.8 | +1.09 |
| | BAD | 5,002 | 9 | 91.96% | 92.76% | −2.50 | −0.80 ± 0.58 | −1.4 | +0.44 |
| MLB strikeouts | GOOD | 629 | 3 | 92.21% | 91.40% | +1.68 | +0.81 ± 1.07 | 0.8 | −0.32 |
| | BAD | 1,117 | 2 | 90.96% | 92.17% | −1.29 | −1.21 ± 0.91 | −1.3 | −1.19 |
| Placed | GOOD | 333 | 2 | 91.29% | 92.56% | +3.15 | −1.27 ± 1.23 | −1.0 | +4.81 |
| | BAD | 113 | 3 | 85.84% | 92.29% | −5.44 | −6.45 ± 2.68 | −2.4 | −20.46 |

**Pooled across the four panels (inverse-variance weights)**

| Band | Flag | Legs | Gap after ± SE | z |
|---|---|---|---|---|
| 0.80+ | GOOD | 9,137 | +0.16 ± 0.37 | 0.5 |
| 0.80+ | BAD | 10,172 | −0.09 ± 0.30 | −0.3 |
| 0.90+ | GOOD | 3,715 | **+0.02 ± 0.36** | 0.1 |
| 0.90+ | BAD | 6,765 | **−0.80 ± 0.44** | −1.8 |
| 0.90+ | NEUTRAL | 14,234 | +0.04 ± 0.21 | 0.2 |

Reading:

- **GOOD is worth nothing.** A cell that looked 1.7 to 3.2 pp better than its price then hit at its price. The one-sided 95% upper bound on the gain at 90c+ is +0.6 pp per leg.
- **BAD is asymmetric but unproven.** It keeps about a third of its shortfall at 90c+ (−0.80 against a prior −1.3 to −5.4), at z −1.8, and nothing across all bands (−0.09).
- **The placed-leg BAD row is the known floor leak.** Its 113 legs are 70 standard YES floors and 43 `*PROT` YES floors under 96c. Section 3.6 shows the flag adds nothing to the rule already in force.

### 3.3 Stability [M]

Chronological halves of the test dates, date-block flags, all bands:

| Panel | GOOD first half | GOOD second half | BAD first half | BAD second half |
|---|---|---|---|---|
| Tracker | +0.89 ± 1.00 (1,592) | +0.07 ± 0.49 (2,102) | +0.86 ± 0.48 (806) | +0.26 ± 0.74 (931) |
| Period | −0.08 ± 1.10 (1,600) | −0.12 ± 1.03 (1,877) | **−1.40 ± 0.59** (2,494) | +0.11 ± 0.73 (3,627) |
| MLB strikeouts | −1.04 ± 1.55 (559) | +1.17 ± 1.04 (669) | −0.40 ± 1.46 (485) | −1.20 ± 1.10 (1,628) |
| Placed | −1.72 ± 1.73 (459) | +0.29 ± 2.96 (279) | −0.34 ± 3.78 (62) | −5.37 ± 2.47 (139) |

The strongest single reading, period BAD in the first half (z −2.4), is +0.11 in the second half. That matches CLA-939's finding that the period-market shortfall fades [R].

Other checks:

- **Cell sign agreement: 28 of 61.** Of the flagged cells with 30 or more forward legs, 28 kept the sign of their prior gap. A coin would give 30.5.
- **Persistence slope.** Regressing each leg's forward miss on its cell's prior gap gives 0.118 ± 0.080 (all bands) and 0.182 ± 0.101 (90c+) pooled. About 12–18% of a cell's record carries forward, with z 1.5–1.8. The 200-pseudo-leg shrinkage used by earlier briefs implies 50–90% for large cells, which is why record adjustments worsen Brier.
- **Largest persistent pair.** NBA period spread legs on the NO side at 90–93c and 95–97c: prior −2.15 and −3.05, after −0.90 ± 0.80 (2,263 legs) and −1.68 ± 1.08 (897 legs). Same sign, not significant, and inside sealed test RT-968-2. I am not raising it as a separate lead.
- **MLB strikeout cells** repeat CLA-961's S961-1 [R]: NO ceilings at 90–93c ran −1.45 ± 1.03 after being flagged (914 legs); YES floors at 90–93c ran +1.47 ± 1.01 (611 legs).

### 3.4 Does a stricter confidence bar help? [M]

Pooled over panels, flag requires both the leg-level and the date-block confidence to clear the bar, at least 60 prior legs:

| Confidence bar | GOOD, all bands | BAD, all bands | GOOD, 90c+ | BAD, 90c+ |
|---|---|---|---|---|
| 0.80 | +0.21 ± 0.32 (11,957) | −0.18 ± 0.30 (12,310) | +0.28 ± 0.31 (4,674) | −0.74 ± 0.41 (7,826) |
| 0.88 (the thread) | +0.16 ± 0.40 (7,716) | +0.15 ± 0.31 (8,762) | +0.15 ± 0.38 (3,328) | −0.64 ± 0.46 (5,989) |
| 0.95 | +0.07 ± 0.55 (4,328) | +0.75 ± 0.47 (4,185) | −0.28 ± 0.50 (2,147) | −0.38 ± 0.63 (3,539) |
| 0.99 | −1.01 ± 1.04 (1,364) | −0.13 ± 1.35 (1,411) | −1.34 ± 0.86 (568) | −0.16 ± 1.36 (1,397) |
| 0.9987 (three sigma) | −0.58 ± 1.35 (399) | +2.70 ± 2.18 (227) | −1.06 ± 0.78 (180) | +2.70 ± 2.18 (227) |

Requiring more history at the 0.88 bar: with 200 prior legs GOOD is +0.31 ± 0.38 and BAD −0.54 ± 0.51 at 90c+; with 500, +0.32 ± 0.50 and −0.45 ± 0.62.

**The more "proven" a winning cell, the lower it lands afterwards** (+0.28, +0.15, −0.28, −1.34, −1.06 at 90c+ as the bar rises; no single row is significant). That is what selection predicts: the cells that clear a high bar are the ones with the luckiest history. A backward-looking three-sigma record is therefore not the same thing as the forward t ≥ 3.0 that the promotion rule requires, and this table is the measured reason.

### 3.5 Leg-level against date-block resampling [M]

CLA-202 adopted "unique legs, game-clustered errors" after finding ticket-row resampling understated error about twofold. On unique legs the picture is different:

| Prior dates in the cell | Flagged by leg-level only | Flagged by date-block only | Flagged by both |
|---|---|---|---|
| Under 10 | 452 legs | 743 | 2,576 |
| 10–29 | 655 | 1,427 | 6,865 |
| 30 or more | 718 | 661 | 7,037 |

With under 30 dates the date-block bootstrap flags about twice as many extra legs as the leg-level one (2,170 against 1,107). My reading [H]: a bootstrap over a handful of dates understates its own error. **Reporting rule, adopted for research tables only: when a cell has fewer than 30 dates, quote the larger of the leg-level and the date-clustered error.** This changes no code path.

### 3.6 Protected floors: the flag against the rule in force [M]

Placed YES floors at ask 0.90+, Dec 1–26, unique legs:

| Group | Legs | Dates | Hit | Ask | Gap ± SE |
|---|---|---|---|---|---|
| `*PROT` YES under 96c | 263 | 6 | 85.93% | 92.28% | −6.35 ± 0.64 |
| `*PROT` YES at 96c+ | 83 | 4 | 100% | 97.54% | +2.46 |
| Standard YES under 96c | 400 | 13 | 89.25% | 92.03% | −2.78 ± 2.05 |
| Standard YES at 96c+ | 5 | 3 | 100% | 96.40% | +3.60 |
| `*PROT` under 96c, flagged BAD | 43 | 1 | 83.72% | 91.16% | −7.44 |
| `*PROT` under 96c, not yet eligible | 220 | 6 | 86.36% | 92.50% | −6.13 ± 0.80 |
| Standard under 96c, flagged BAD | 70 | 7 | 87.14% | 92.99% | −5.84 ± 4.10 |
| Standard under 96c, flagged not BAD | 118 | 7 | 91.53% | 91.30% | +0.23 ± 2.16 |
| Standard under 96c, not yet eligible | 212 | 8 | 88.68% | 92.11% | −3.43 ± 3.31 |

The six-date errors on protected floors are optimistic (few clusters); CLA-201 measured 2.3 pp by game on a similar set [R].

- The 96c line separates the two groups cleanly: 88 of 88 at 96c+, in line with CLA-945's 85 of 85 [R].
- **The record gate was late.** A protected-floor cell needed 5 dates and 60 legs before it could be flagged, so it flagged one date (43 legs) after 220 legs had gone unflagged at −6.1 pp. A fixed price rule has no warm-up.
- Within standard floors under 96c, BAD against not-BAD differs by 6.1 pp with an error of about 4.6: suggestive, z 1.3, not usable.

### 3.7 Sixteen-leg selection [M]

Take the 16 highest mids per date at 90c+ (ties shared), then repeat after removing BAD cells or keeping only GOOD cells:

| Panel | Dates | Hits, all eligible | Hits, BAD removed | Change ± SE | GOOD only against all (same dates) |
|---|---|---|---|---|---|
| Tracker | 16 | 15.510 | 15.525 | +0.015 ± 0.018 | −0.056 ± 0.045 (15 dates) |
| Period | 43 | 15.171 | 15.005 | −0.166 ± 0.152 | −0.050 ± 0.166 (28 dates) |
| MLB strikeouts | 143 | 15.115 | 15.096 | −0.019 ± 0.019 | one date only |
| Placed, flag-eligible legs | 8 | 14.874 | 15.309 | +0.435 ± 0.155 | +0.405 ± 0.215 (5 dates) |

The placed row looks like a gain. It is the 96c rule again. On all placed legs at 90c+ (13 dates, no warm-up exclusion):

| Arm | Hits of 16 | Change against all ± SE |
|---|---|---|
| All placed legs | 15.187 | — |
| BAD cells removed | 15.274 | +0.087 ± 0.059 |
| Rule in force: no YES floor under 96c | 15.357 | +0.071 ± 0.063 (12 dates) |
| Rule in force plus BAD removed | 15.357 | identical to the rule alone |

**Once the 96c floor rule is applied, the flag removes nothing further from a 16-leg slate.**

A side measurement for slip builders. The 16 highest mids of a date fall short of the sum of their mids on every panel: tracker −0.138 hits ± 0.166, period −0.176 ± 0.102, MLB −0.057 ± 0.069, placed −0.088 ± 0.187; pooled −0.098 ± 0.052 (z −1.9), about −0.6 pp per leg. (The pool is inverse-variance over the four panels; the tracker and placed panels share December dates, so the pooled error is somewhat optimistic.) Choosing the highest quotes on a board selects some quote noise. It is not significant and not a rule; it argues against reading the top of the board as safer than its price says.

---

## 4. Test 2 — agreement gate with an independent second estimator

**Claim [C].** Thread `1r21vru`: bet only when the top models agree. CLA-202 rejected the gate because our model and the mid are not independent, and set a reopening condition: a second estimator not anchored to the leg's own price.

**Estimator.** For a leg on a ladder (several strikes of one market), fit the other rungs' prices and read the fitted value at this leg's strike, leaving the leg's own quote out (CLA-957's arms [R]). AGREE: own mid ≥ 0.90 and ladder value ≥ 0.90. DISAGREE: own mid ≥ 0.90 and ladder value < 0.90. "Matched" compares disagree and agree legs within the same one-cent mid bin. "Min arm" scores min(mid, ladder value) against the mid; a positive number means the conservative arm is worse.

**Period markets (NBA, Nov 6–Dec 26; no NHL period ladder had enough rungs at 90c+)** [M]

| Ladder arm | Agree legs | Agree gap | Disagree legs | Disagree hit / mid | Disagree gap ± SE | Matched, disagree − agree | Min arm Brier change ×10⁴ |
|---|---|---|---|---|---|---|---|
| 4 nearest rungs | 12,342 | −0.10 | 1,029 | 89.50% / 90.38% | −0.88 ± 0.99 | −1.60 | −0.39 ± 0.38 |
| 2 nearest | 12,400 | −0.15 | 1,584 | 89.58% / 90.66% | −1.08 ± 0.71 | −1.61 | +0.34 ± 0.53 |
| All other rungs | 12,220 | −0.10 | 1,056 | 89.30% / 90.37% | −1.07 ± 1.10 | −1.60 | −0.48 ± 0.51 |
| Centre rungs only | 11,493 | −0.07 | 1,753 | 89.85% / 90.61% | −0.76 ± 0.79 | −1.35 | −0.42 ± 0.79 |
| 4 nearest, quotes ≤ 3c wide | 5,821 | −0.01 | 309 | 90.94% / 90.25% | +0.69 ± 1.97 | **−0.06** | +0.05 ± 0.33 |
| 4 nearest, first half | 6,149 | −0.13 | 628 | 89.17% / 90.48% | −1.31 ± 1.17 | −1.76 | −0.38 ± 0.66 |
| 4 nearest, second half | 6,193 | −0.07 | 401 | 90.02% / 90.24% | −0.21 ± 1.79 | −1.39 | −0.40 ± 0.39 |

**Tracker ladders (NBA props, NCAAB totals and spreads, Dec 3–26)** [M]

| Subset, 2-nearest arm | Agree legs | Agree gap | Disagree legs | Disagree hit / mid | Disagree gap ± SE | Ladder value on disagree legs | Min arm Brier change ×10⁴ |
|---|---|---|---|---|---|---|---|
| All | 3,212 | −0.66 | 349 | 91.98% / 90.90% | +1.08 ± 1.75 | 87.39% (4.6 pp too low) | +4.32 ± 2.38 |
| YES player floors | 149 | −0.20 | 130 | 92.31% / 91.10% | +1.20 ± 2.46 | 85.66% (6.6 pp too low) | +29.04 ± 21.94 |
| NO player ceilings | 732 | −0.12 | 13 | too few | — | — | +0.27 ± 0.55 |
| Spreads and totals | 2,331 | −0.86 | 206 | 91.75% / 90.78% | +0.96 ± 2.27 | 88.43% | +2.79 ± 2.31 |
| All, first half | 1,403 | −0.72 | 140 | 90.71% / 90.78% | −0.07 ± 2.76 | 88.48% | −0.72 ± 2.14 |
| All, second half | 1,809 | −0.61 | 209 | 92.82% / 90.97% | +1.85 ± 2.29 | 86.67% | +8.17 ± 3.15 |

Reading:

- **Period markets:** disagree legs sit 0.8 to 1.1 pp under their own mid, inside one to one-and-a-half errors, and about 1.5 pp under agree legs at the same price. On quotes 3c wide or tighter the matched difference is −0.06. So the gate is a wide-quote detector, and wide quotes are already handled by the width block (CLA-781 [R]) and CLA-957's shadow arm S957-1 [R].
- **Prop and line ladders:** disagree legs hit above their mid. The ladder value is the one that is wrong, by 4.6 pp overall and 6.6 pp on YES floors. An agreement veto would remove 130 of 279 quoted YES floors at 90c+ that hit 92.3%.
- **Verdict: rejected.** The reopening condition was met in form (an estimator that does not use the leg's own quote) and failed in result. A sportsbook consensus with timestamps remains the only untested second estimator; CLA-573 found the Kalshi mid at least as accurate as book closes [R].

---

## 5. Test 3 — "bigger claimed edges underperform smaller ones" (new row 105)

**Claim [C].** Thread `1tn8ydm`, six months of a sports model: the larger the model's claimed edge over the market, the worse the realized result.

**Test [M].** Tracker universe `CLA-781_scripts/g781.jsonl`, legs with mid ≥ 0.50, quote width ≤ 5c and a production calibrated probability on file: 29,708 legs, 22 dates. Claimed edge = calibrated model probability − tight mid. Buckets fixed in advance.

| Claimed edge (pp) | Legs | Mean claimed | Hit | Mid | Realized against mid ± SE | Realized against model | Brier, mid | Brier, model |
|---|---|---|---|---|---|---|---|---|
| ≤ −10 | 1,117 | −14.11 | 90.69% | 90.77% | −0.08 ± 0.91 | +14.03 | 0.0821 | 0.1035 |
| −10 to −5 | 1,508 | −7.10 | 90.12% | 88.97% | +1.15 ± 0.84 | +8.25 | 0.0871 | 0.0937 |
| −5 to −2 | 1,714 | −3.29 | 87.75% | 87.31% | +0.44 ± 0.91 | +3.73 | 0.1029 | 0.1042 |
| −2 to +2 | 18,638 | +0.39 | 85.32% | 84.77% | +0.55 ± 0.23 | +0.16 | 0.1187 | 0.1186 |
| +2 to +5 | 3,291 | +3.10 | 80.37% | 80.00% | +0.37 ± 0.69 | −2.74 | 0.1448 | 0.1456 |
| +5 to +10 | 1,713 | +7.16 | 80.27% | 79.59% | +0.68 ± 1.04 | −6.48 | 0.1494 | 0.1538 |
| > +10 | 1,727 | +16.60 | 66.01% | 66.48% | −0.47 ± 1.57 | −17.08 | 0.2156 | 0.2490 |

At mid 0.90+:

| Claimed edge (pp) | Legs | Realized against mid ± SE | Realized against model |
|---|---|---|---|
| ≤ −10 | 658 | +1.06 ± 0.67 | +15.89 |
| −10 to −5 | 732 | −0.29 ± 0.84 | +6.80 |
| −5 to −2 | 844 | +0.43 ± 0.67 | +3.75 |
| −2 to +2 | 6,298 | +0.20 ± 0.29 | −0.15 |
| +2 to +5 | 743 | −0.49 ± 1.05 | −3.53 |
| +5 to +10 | 408 | +2.51 ± 1.09 | −4.07 |

Share of the claimed edge that is realized (slope of hit − mid on claimed edge, date-clustered): **−0.017 ± 0.061** on all legs, −0.005 ± 0.044 at 90c+, −0.128 ± 0.076 in the first half of dates and +0.130 ± 0.065 in the second.

Reading:

- The thread's claim holds in its limiting form. Where the model claims +16.6 pp over the mid, the legs hit 0.5 pp under the mid and 17.1 pp under the model. Where it claims −14.1 pp, they hit at the mid.
- The mid beats the model on Brier in six of seven buckets and ties in the seventh.
- Edges beyond ±2 pp are almost all NCAAB lines; 13,730 of 14,524 NBA legs sit within ±2 pp of the mid, so this is not a test of the NBA prop model's disagreements.
- The +5 to +10 bucket at 90c+ (+2.51 ± 1.09, z 2.3, 408 NCAAB legs) is one of 13 bucket rows and the half-sample slopes change sign. I do not read it as a signal.
- **No new rule.** It is a fresh confirmation, on 29,708 legs, that the tight mid is the leg probability and a model disagreement is not evidence (CLA-794, CLA-950 [R]).

---

## 6. Test 4 — goalie-pull timing as a tail-total filter (new row 96)

**Claim [C].** Thread `kzbz6o` (r/hockey): teams pull the goalie later than the numbers say they should. Leg mapping [H]: extra-attacker time produces goals at a high rate, so a pair of teams that pull early could fatten the right tail that NHL NO-Over boosters depend on.

**Data [M].** 600 games of 2026-27 play-by-play (Sep 29–Dec 22), `research/nhl/cos050_cos051_2026-12-22/phys/pbp/`. Net-empty time is measured in the last five minutes of the third period from the situation code between consecutive events.

| Quantity | Value |
|---|---|
| Mean total goals; SD | 6.35; 2.35 |
| P(total ≥ 7), ≥ 8, ≥ 9, ≥ 10, ≥ 11 | 48.3%, 26.7%, 18.3%, 7.7%, 5.8% |
| Net-empty time per game; games with any | 55.6 s; 64% |
| Goals while a net is empty, per game | 0.353 into the empty net + 0.148 by the extra-attacker side = 0.50 (7.9% of all goals) |
| Scoring rate while a net is empty | 0.542 goals per minute |
| Team trails by 1–2 entering the last five minutes | 27.1% of team-games (325) |
| Pull time in those games: mean; game-level SD | 80.5 s; 53.8 s |
| Team means (31 teams with 6+ such games): observed SD; sampling noise | 17.6 s; 17.3 s |
| **Implied true between-team SD** | **3.5 s** |
| Split-half correlation of team means (22 teams) | 0.215 |

**Bound.** If both teams are one true SD more aggressive, the game gains 2 × 0.271 × (3.5 / 60) × 0.542 = 0.017 goals. Around a mean of 6.35 that moves P(total ≥ 8) by +0.25 pp and P(total ≥ 10) by +0.14 pp. Using the noise-inflated observed SD instead gives +1.25 pp and +0.71 pp as an outer limit.

**Direct check.** For the 337 games where both teams had three or more earlier trailing games, total goals against the pair's as-of mean pull time: −0.047 ± 0.40 goals per 100 seconds (z −0.12). P(total ≥ 8) is 26.6% in the low third (113 games) and 27.7% in the high third (112).

**Verdict: rejected.** Pull timing is a game-state event, not a stable team trait this season. It adds nothing to the goalie, expected-goals and referee filters already on the booster. The measurement is approximate (delayed-penalty pulls are included, and time is attributed to the code of the earlier event), which widens the noise but cannot hide a trait of useful size.

---

## 7. Main-line accuracy benchmark (new row 68, and the 75% target)

**Claim [C].** Thread `10ewy7l`: a neural network predicts NBA games with about 77% accuracy.

Accuracy of simply picking the market favourite, by how strong the favourite is [M]. Sources: `CLA-573_scripts/tg_nba.jsonl` and `tg_nfl.jsonl` (closing spreads) and `clv_book_rows.jsonl` (closing no-vig probabilities). NHL is not in those extracts.

| Sport (games, period) | All favourites | Selection that reaches about 75% | A stronger selection |
|---|---|---|---|
| NBA (344, Oct 20–Dec 25 2026) | 68.3% | spread 6.5+: **77.4%** on 45% of games | spread 8.5+: 80.7% on 32% |
| NFL (3,014, 2016–2026) | 66.4% | spread 4.5+: **76.6%** on 49% of games | spread 6.5+: 80.1% on 33% |
| NCAAB (2,065, Nov 1–Dec 23 2026) | 73.4% | close ≥ 0.60: **81.0%** on 77% of games | close ≥ 0.75: 90.1% on 50% |
| NCAAF (307, Oct 27–Dec 26 2026) | 72.1% | close ≥ 0.60: **78.1%** on 74% of games | close ≥ 0.75: 86.2% on 36% |
| MLB (10,453, 2021–Aug 2025) | 58.1% | close ≥ 0.75: 74.4% on 0.4% of games | close ≥ 0.65: 69.3% on 14% |

Reading:

- **A 77% NBA accuracy figure is what the closing line gives on favourites of 6.5 points or more.** Without the price of each pick, an accuracy number says nothing about skill.
- **Measured position against the 75%+ main-line target.** Taking the market favourite already clears 75% on about half the NBA and NFL slate and on roughly three quarters of college games. It does not in MLB, where 75% games are 4 in 1,000. In every sport the realized accuracy tracks the mean price of the selection, so the route to 75% and beyond is selection by price (which the winning-side anchor already does), not a claimed model edge (section 5).
- Small-sample warning: NBA 6.5+ favourites won 86.8% in the first half of the season (76 games) and 68.4% in the second (79 games).

---

## 8. Class tables requested by the brief [M]

Hit rate and calibration by class and price band on the four panels, no flag applied. Brier is of the mid (ask for placed legs).

**Protected and standard YES floors**

| Panel, class | Band | Legs | Dates | Hit | Mid | Gap ± SE | Brier |
|---|---|---|---|---|---|---|---|
| Placed `*PROT` YES | 90–93 | 148 | 6 | 85.14% | 91.07% | −5.94 ± 0.98 | 0.1309 |
| | 93–95 | 91 | 5 | 86.81% | 93.52% | −6.70 ± 3.12 | 0.1187 |
| | 95–97 | 45 | 5 | 93.33% | 95.47% | −2.13 ± 3.31 | 0.0621 |
| | 97+ | 62 | 3 | 100% | 98.06% | +1.94 | 0.0004 |
| Placed standard YES | 90–93 | 250 | 12 | 89.60% | 91.00% | −1.40 ± 2.41 | 0.0934 |
| | 93–95 | 130 | 13 | 86.92% | 93.53% | −6.61 ± 2.51 | 0.1179 |
| | 95–97 | 24 | 5 | 100% | 95.17% | +4.83 | 0.0024 |
| Tracker YES floors | 90–93 | 565 | 18 | 90.97% | 91.22% | −0.25 ± 1.03 | 0.0823 |
| | 93–95 | 240 | 18 | 93.75% | 93.74% | +0.01 ± 1.55 | 0.0585 |
| | 95–97 | 90 | 18 | 95.56% | 95.79% | −0.23 ± 1.97 | 0.0421 |
| MLB strikeout YES floors | 90–93 | 1,091 | 172 | 92.94% | 91.37% | +1.57 ± 0.75 | 0.0658 |
| | 93–95 | 397 | 136 | 92.70% | 93.69% | −1.00 ± 1.24 | 0.0676 |

Quoted YES floors in the tracker universe hit at their mid. The floors we *placed* under 96c did not. That gap between the universe and our selection is the standing reason for the 96c rule (CLA-296, CLA-808 [R]); nothing in the 120 threads addresses it.

**NO ceilings (right-tail breakouts)**

| Panel | Band | Legs | Dates | Hit | Mid | Gap ± SE | Brier |
|---|---|---|---|---|---|---|---|
| Tracker NO props | 90–93 | 1,565 | 19 | 92.52% | 91.36% | +1.16 ± 0.58 | 0.0695 |
| | 93–95 | 834 | 19 | 93.65% | 93.78% | −0.14 ± 0.98 | 0.0596 |
| | 95–97 | 650 | 18 | 95.85% | 95.73% | +0.12 ± 0.91 | 0.0399 |
| | 97+ | 198 | 17 | 96.97% | 97.34% | −0.37 ± 0.93 | 0.0294 |
| Placed NO props | 90–93 | 599 | 14 | 92.82% | 91.03% | +1.79 ± 1.08 | 0.0668 |
| | 93–95 | 401 | 14 | 94.26% | 93.51% | +0.76 ± 0.81 | 0.0540 |
| | 95–97 | 48 | 7 | 91.67% | 95.31% | −3.65 ± 2.90 | 0.0776 |
| MLB strikeout NO ceilings | 90–93 | 1,676 | 184 | 89.80% | 91.39% | −1.59 ± 0.76 | 0.0917 |
| | 93–95 | 1,601 | 181 | 93.63% | 93.90% | −0.27 ± 0.58 | 0.0597 |
| | 95–97 | 1,053 | 180 | 94.87% | 95.71% | −0.84 ± 0.64 | 0.0487 |

**Tail-total, spread and team-total boosters**

| Panel | Band | Legs | Dates | Hit | Mid | Gap ± SE | Brier |
|---|---|---|---|---|---|---|---|
| Tracker lines | 90–93 | 1,823 | 19 | 91.17% | 91.28% | −0.12 ± 0.84 | 0.0804 |
| | 93–95 | 1,084 | 19 | 93.36% | 93.75% | −0.40 ± 0.94 | 0.0620 |
| | 95–97 | 1,223 | 19 | 96.73% | 95.81% | +0.92 ± 0.63 | 0.0317 |
| | 97+ | 1,245 | 19 | 97.99% | 97.50% | +0.49 ± 0.54 | 0.0198 |
| Period lines | 90–93 | 6,216 | 49 | 90.75% | 91.28% | −0.53 ± 0.43 | 0.0839 |
| | 93–95 | 3,334 | 49 | 93.85% | 93.68% | +0.17 ± 0.44 | 0.0577 |
| | 95–97 | 1,312 | 48 | 94.21% | 95.54% | −1.33 ± 0.86 | 0.0547 |
| Period winners | 95–97 | 1,270 | 48 | 95.51% | 95.70% | −0.18 ± 0.56 | 0.0429 |

Outside our own placed YES floors, no band is more than 2.1 errors from its mid (23 rows). The mid is the calibrated probability for every class; the exceptions are the YES floors we placed under 96c.

---

## 9. Effect on the six priorities

| Priority | What this pass found | Evidence |
|---|---|---|
| Protected star floors | The 96c rule stands and needs no record gate beside it. A record gate reaches a verdict about 220 legs late | 3.6 |
| Right-tail breakouts (NO ceilings) | Calibrated at the mid in every band; the record flag and the agreement gate add nothing. MLB NO ceilings at 90–93c repeat the existing shadow lead | 3.3, 8 |
| Independent tail-total and spread boosters | Period and tracker lines calibrated; the ladder disagreement is a wide-quote marker; goalie-pull timing rejected | 4, 6, 8 |
| Dabble 16-leg accuracy | Removing "proven loser" cells changes a 16-leg slate by +0.015, −0.166 and −0.019 hits on three panels; zero beyond the 96c rule on placed legs | 3.7 |
| Combo multiplier efficiency | Nothing in the table bears on the price side. The 16 highest mids of a board run about 0.6 pp per leg under their mids (z −1.9), so the top of the board is not safer than priced | 3.7 |
| Pre-bet and post-mortem auditing | Two reporting rules: a backward three-sigma record is not forward evidence (3.4); under 30 dates, quote the larger of the two errors (3.5) | 3.4, 3.5 |

---

## 10. Specifications (shadow only; nothing here places, sizes or blocks a bet)

### 10.1 Feature definitions and thresholds

| Name | Definition | Value |
|---|---|---|
| `cell` | `cls + "|" + band`, band from `round(mid × 1000)`: 800–849, 850–899, 900–929, 930–949, 950–969, 970+ | — |
| `n_prior`, `dates_prior` | legs and distinct game dates of the same panel and cell dated before the candidate | eligible at 60 and 5 |
| `prior_gap` | mean of (hit − mid) over those legs | — |
| `conf_leg` | Φ(prior_gap ÷ (sd ÷ √n)) | — |
| `conf_block` | share of 300 date-resampled ratio means above zero (seed 968) | — |
| `flag` | GOOD if min(conf_leg, conf_block) ≥ 0.88; BAD if max(…) ≤ 0.12; else NEUT; INSUFF if not eligible | telemetry |
| `shadow_p` | mid + 0.15 × prior_gap for BAD cells, else mid (0.15 is the pooled persistence share of 3.3) | reported, never used |
| `action` | always `"NONE"` | — |

### 10.2 Pseudocode

```
for each candidate leg L (panel, date d, class, mid):
    H = graded legs with same panel and cell, game date < d          # never a sealed date
    if len(H) < 60 or dates(H) < 5: flag = INSUFF
    else:
        g  = mean(hit - mid over H)
        c1 = Phi(g / (sd(H) / sqrt(len(H))))
        c2 = share of 300 date-block resamples with ratio mean > 0
        flag = GOOD if min(c1, c2) >= 0.88 else BAD if max(c1, c2) <= 0.12 else NEUT
    emit shadow row; action = "NONE"
```

### 10.3 Prototype (executed)

`CLA-968_scripts/cla968_record_gate_shadow.py`, standard library plus numpy. Run on 2026-12-30: self-test passed (9 assertions, including the earlier-dates-only check and the holdout guard), then the frozen table was written for the first sealed date.

Frozen cells as of Dec 26 (`frozen_cell_flags_dec26.json`, 133 cells): tracker 12 GOOD / 3 BAD / 25 NEUT / 10 INSUFF; period 7 / 6 / 19 / 13; MLB 1 / 3 / 6 / 2; placed 1 / 4 / 6 / 15. BAD cells at 90c+ are: NBA period spread NO at 90–93c and 95–97c, NHL period spread NO at 90–93c, NBA period winner at 93–95c, NBA period total YES at 95–97c, NCAAB spread NO at 93–95c, NCAAB total NO at 97c+, placed `*PROT` YES at 90–93c and 93–95c, placed standard YES at 93–95c.

Two cells are GOOD only because every leg hit (NCAAB winners at 97c+, NBA period winners at 97c+). A band where nothing has missed yet always shows a positive gap; that is a property of the price ceiling, not evidence.

### 10.4 Shadow-output schema `cla968.record_gate_shadow.v1`

```json
{"schema": "cla968.record_gate_shadow.v1", "src": "plc", "d": "2026-12-27", "cls": "plc/PROT_YES", "m": 0.915,
 "cell": "plc/PROT_YES|90-93", "n_prior": 148, "dates_prior": 6, "prior_gap": -0.05939,
 "conf_leg": 0.0214, "conf_block": 0.02, "flag": "BAD", "shadow_p": 0.9061, "action": "NONE"}
```

### 10.5 Promotion and demotion criteria

| Item | Status | To move |
|---|---|---|
| GOOD flag (trust a class on its record) | **Rejected, family closed.** Three nulls: CLA-202 section 4.2, CLA-952 class shifts [R], this pass | No pass 5. Reopen only if RT-968-1 passes |
| BAD flag as a veto | **Rejected; telemetry only** | RT-968-2: gap ≤ −1.5 pp with z ≤ −3.0 on 2,000+ legs over 10+ dates at 90c+, same sign in both halves, measured outside YES floors under 96c. Then single-contract paper test, then Blaine's decision |
| Agreement gate | **Rejected** | RT-968-3, or a timestamped sportsbook consensus that beats the mid on Brier in two windows of 1,500+ legs |
| Model edge over the mid | **Stays at zero weight** | RT-968-4: realized share ≥ 0.5 with z ≥ 3.0 |
| Goalie-pull feature | **Rejected** | Not reopened; the bound is structural |
| Larger-of-two-errors reporting rule | **Adopted** for research tables | No code path |
| Table hygiene (drop crossposts, filter to sport and betting subreddits, capture comments for search-discovered rows) | **Recommendation** to the harvester's owner | I did not read or edit `harvest_reddit_alpha.py` |

Sealed tests RT-968-1 to RT-968-4 are written out with forecasts in `CLA-968_scripts/sealed_forward_tests_dec27_on.json`. They are to be scored on Dec 27–Jan 9 games only after those results are released.

---

## 11. Multiple-testing ledger

`CLA-968_scripts/multiple_testing_ledger.jsonl`: **319 looks, 0 promoted.**

| Family | Looks | Largest \|z\| | Note |
|---|---|---|---|
| Record gate, panel × flag × band | 32 | 2.4 | Placed BAD at 90c+: the known floor leak |
| Category and half splits | 34 | 2.4 | Period BAD, first half only |
| Confidence and history sweep | 60 | 1.8 | |
| Persistence slopes | 10 | 2.1 | Period panel at 90c+ |
| Flagged-cell table | 61 | — | 28 of 61 keep their sign |
| 16-leg selection arms | 22 | 2.8 | Placed, flag-eligible subset; equals the 96c rule |
| Agreement gate | 48 | 2.6 | Conservative arm worse than the mid, tracker ladders, second half |
| Claimed-edge buckets and slopes | 49 | 2.4 | Bulk bucket: mid slightly low |
| Goalie pull | 3 | 0.1 | |

With 319 looks, about 16 would exceed |z| 2 by chance; roughly a dozen did. None points toward promoting anything: they are the placed YES-floor leak under 96c, readings against the gate under test, or readings that fade or change sign in the other half of the sample. (Bands where every leg hit show huge z values with near-zero error; those are price-ceiling artefacts and are not counted.)

---

## 12. Not verified, and caveats

- **Thread labels are my judgment** from titles and the harvest's metadata. I did not read the 42 new posts' full text. Thread text was treated as claims only; no instruction in any post was followed.
- **The table can change again.** The harvester regenerated the catalog at 07:34 AM PT; line numbers and ranks refer to the file as read at 07:41 AM PT.
- **Panels are sibling extracts.** I did not rebuild `u_all.jsonl`, `g781.jsonl`, `lf957.jsonl` or `lk957.jsonl` from raw; their builders are documented in CLA-952, CLA-781 and CLA-957. Placed legs carry the ask, not a mid, so their gaps are about 0.5–1 pp more negative than a mid-based gap would be.
- **Few clusters.** The placed panel has 17 dates and protected floors 6; date-clustered errors there are optimistic. The tracker panel's flagged period is 16 dates.
- **Pooled numbers use inverse-variance weights across panels of different sports and seasons.** They summarize; they are not a single population.
- **Record-adjusted Brier uses one shrinkage setting** (200 pseudo-legs). CLA-952 and CLA-780 tested other weights and found none that beat the mid [R].
- **Top-16 tables share ties** at the cut-off, so hits can be fractional. I did not use perfect-slate counts for that reason.
- **Claimed-edge test covers NCAAB disagreements almost exclusively**; NBA and NHL model probabilities sit within 2–5 pp of the mid.
- **NHL pull time is approximate** and the season sample is 600 games; the as-of regression has 337.
- **Main-line table** has no NHL and uses different seasons per sport. NBA and NFL rows use spreads, college and MLB rows use no-vig closing probabilities.
- **Sealed period.** Nothing from Dec 27 onward was scored. CLA-202's closing-line-first promotion criteria (14 slates from Dec 27) therefore remain unevaluated.
- **Session friction.** Three compound shell commands were refused by the permission layer (a directory change combined with a write, two heading searches, one multi-step patch). Each was redone as separate steps; no result depends on a refused command.
- **Reproducibility.** The first walk-forward run iterated cells in unordered-set order, which made near-threshold bootstrap flags vary between runs. I fixed the order, reran twice, and confirmed identical output (checksum in the README). All numbers in this report are from the fixed run.

---

## 13. Files

All under `research/claude_architect/reports/CLA-968_scripts/`:

| File | Content |
|---|---|
| `s1_catalog_drift.py`, `o1_catalog_drift.json` | Table diff against the Dec 27 snapshot |
| `s2_confidence_gate_wf.py`, `o2_confidence_gate.json`, `o2_stdout.txt`, `wf968_flags.jsonl` | Walk-forward record gate; 64,282 legs with flags, confidences and prior gaps |
| `s2b_gate_detail.py`, `o2b_gate_detail.json` | Sweeps, pooled gaps, slopes, cell table, placed floors, class-band tables |
| `s3_agreement_and_edge.py`, `o3_agreement_edge.json` | Agreement gate, claimed-edge buckets, harvest path of new rows |
| `s4_extras.py`, `o4_extras.json` | Placed 16-leg arms; college and MLB main-line table |
| `s5_nhl_pull_and_mainline.py`, `o5_nhl_pull_mainline.json` | Goalie-pull bound; NBA and NFL main-line table |
| `s6_top16_shortfall.py`, `o6_top16_shortfall.json` | Top-of-board shortfall |
| `cla968_record_gate_shadow.py`, `frozen_cell_flags_dec26.json` | Shadow layer (executed) and frozen cell table |
| `sealed_forward_tests_dec27_on.json` | RT-968-1 to RT-968-4 |
| `multiple_testing_ledger.jsonl` | Looks by family |
| `README.md` | How to rerun, with check values |

No production file, database, daemon, queue or git state was touched. No bet, RFQ or order was created.
