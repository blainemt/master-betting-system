# CLA-195 — Walk-forward validation: reverse-engineered top traders

Author: Claude Architect (Worker 2). Written 2026-12-27, 02:02–02:20 PT.
Reference: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Reverse-engineered top traders" (lines 47–50) and queue item EXT-003 (line 67).
Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research and shadow specification only. No bets, no RFQs, no database opens, no production edits.

---

## 1. Verdict

**Reject for promotion.** None of the rules copied from the three trader profiles improves the hit rate or the calibration of our 90%+ legs, protected floors, NO ceilings or tail-total boosters when fitted on earlier dates and scored on later ones. One narrow reading produced a lead worth logging in shadow, and nothing else.

| # | Rule taken from the reference | Where tested | Out-of-sample result | Verdict |
|---|---|---|---|---|
| R1 | Enter only in the 50–70c band (88M wallet) | 2,513 tight tracked legs, 464 placed legs | Sign flips by sport and window; standard errors 2–7 pp | Reject |
| R2 | Never buy below 30c (88M wallet) | 29,441 mirrored longshot sides | Longshot takers lose 5–66% of stake in every band, but from the spread, not from a mid-price bias | Already satisfied (12 of 7,670 placed legs were under 30c); no new rule |
| R3 | Buy when devigged sportsbook probability exceeds the market price by 3 pp or more (Swisstony) | 11,868 Kalshi NCAAB moneyline, spread and total legs | Fires on 3.4% of legs; those legs hit 2.8–4.2 pp **under** the ask and 8–9 pp under the book's own claim | Reject |
| R3b | Softer form: keep a tail-total leg only when the book-derived probability is at or above the ask | 790 NCAAB total legs 25+ points from the close | Kept legs 103 of 105 (ask 94.2c); dropped legs 650 of 685 (ask 96.9c); same sign in both windows and both sides, z about 2 | Shadow only |
| R4 | Prefer NO over YES; the favourite side is under-priced (Kalshi aggregate flow) | 9,450 tight 90c+ legs, walk-forward | A side offset learned on earlier dates loses to the plain mid in NBA, NCAAB and NHL | Reject |
| R5 | Put more dollars on high-conviction legs (88M wallet, Swisstony Kelly) | 7,670 unique placed legs, $1,295.36 staked | Legs with model 3+ pp above the ask ran −0.8 pp (earlier window) and −3.2 pp (later window) against the ask | Reject; keep flat stakes |
| R6 | Small taker probe, then a cascade of resting orders at better prices | 672 saved RFQ observations | No combo was quoted twice at different times, so there is no sequence to test | Not testable from disk |

The 88M wallet traded tennis and soccer, which are outside our six sports. Only its mechanics were tested, on our own sports.

What the tests do confirm, again: the Kalshi mid is the calibrated number, the ask costs about 1 pp at 90c+, and neither a sportsbook number captured at the close nor our own model beats that mid on later dates.

**Standing rules are unchanged by anything here.** Protected Picks stays on for every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, a capped ceiling rung is replaced by a different player and not by a tighter rung, and stakes stay flat in dollars.

---

## 2. What the topic contains

The section profiles three sources. I split them into the six rules above.

1. **"88M" Polymarket wallet** (tennis 83% of trades). Claimed mechanics: a small taker probe, then many resting orders at improving prices; profitable entries at $0.50–$0.70 (+15.2% and +31.1% return in the two halves of that band); consistent losses below $0.30; the top 5% of fills carry 51.5% of capital.
2. **Swisstony** (Polymarket sports). Edge defined as devigged sportsbook probability minus the prediction-market price; trade only above about 3 pp; hold to settlement; fractional Kelly stakes.
3. **Kalshi aggregate flow** (Becker; CEPR). Takers lose and makers win by about 1.1 pp each; 5c contracts win 4.18% of the time; makers buying NO do better than makers buying YES.

Prior status in the repo:

- EXT-003, the Freebuff item created for this section, never ran. `research/freebuff_runs/logs/EXT-003_reverse_engineered_sharp.status.json` records the session closed by the daemon after 1,921 seconds with no study written.
- Related finished studies in `research/freebuff_runs/MASTER_FINDINGS.md`: XRES-026 (retail YES bias and high-probability NO legs, NO EDGE, with NO-minus-YES calibration of −2.0 and −3.1 pp in two folds, opposite the hypothesis), FBQ-217 (resting orders one cent below the ask in the 45–80c zone, NO EDGE, filled return −1.97% and −1.58% against +0.15% and +0.51% for takers), FBQ-344 (stale ask against sharp-book moves at 35–65c, NO EDGE, 0 of 224 cells significant), FBQ-354 (longshot YES resting orders, −49.6% and −38.4% return on 80 and 23 rows).
- No wallet data, no Polymarket quotes and no Kalshi public trade tape with taker side are on disk, so the profiles themselves cannot be re-derived. Everything below tests the *rules* on our own legs.

---

## 3. Data and method

Python and DuckDB are refused in this runner, so every number comes from single-line `jq` programs over JSONL extracts saved by earlier briefs. The programs are in `research/claude_architect/reports/CLA-195_scripts/README.md`.

| Panel | Rows | Dates | Used for |
|---|---|---|---|
| `CLA-174_scripts/panel_ft.jsonl` + `panel_dec26.jsonl` | 32,368 graded tracked Kalshi legs (NBA props 15,313; NCAAB lines 14,626; NHL points 2,429), last pregame bid and ask | Dec 3–26 | R1, R2, R4 |
| `CLA-090_scripts/legs_fl.jsonl` joined to `CLA-113_scripts/games_ncaab.jsonl` | 381 moneyline and 5,350 spread legs with the DraftKings close | Dec 3–25 | R3 |
| `CLA-119_scripts/kal_tot2.jsonl` | 6,137 NCAAB total legs with a walk-forward distance-from-close probability | Dec 3–23 | R3, R3b |
| `CLA-113_scripts/steam_legs.jsonl` | 94,940 synthetic tail legs, six sports, stale (open) and refreshed (close) probability | 2021–2026 | R3 mechanism |
| `CLA-177_scripts/tl.jsonl` | 16,603 ticket-leg rows from 528 graded Kalshi tickets; 13,139 priced core-sport rows; 7,670 unique legs | Sep 23–Dec 25 | R1, R5, protected floors |
| `CLA-183_scripts/wf.jsonl` | 7,228 walk-forward legs with game id | Dec 8–25 | 16-leg selection |
| `CLA-088_scripts/legs_u.jsonl` | 962 graded unique Dabble legs (NBA 476, NHL 446, NFL 40) | Oct 21–Dec 11 | Dabble |
| `CLA-079_scripts/obs.jsonl` | 672 RFQ fills and quotes | Sep–Dec | R6 |

Definitions used throughout:

- **Ask**: the price we would pay for our side. **Mid**: the midpoint of bid and ask. **Tight**: bid-ask width of 5c or less (the width cliff found in CLA-174 sits at 8c+).
- **Against ask / against mid**: hit rate minus the mean ask or mid, in percentage points (pp).
- **SE**: standard error clustered by slate date (by game where stated).
- **Windows**: tracked legs use Dec 3–14 (earlier), Dec 15–25 (later) and Dec 26 (holdout, NBA and NHL only). NCAAB line tests split at Dec 13. Any fitted number uses strictly earlier dates.
- **Book probability**: for moneylines, the no-vig DraftKings close; for spreads, the share of 1,417 pre-December game residuals (home margin plus closing home spread) beyond the rung; for totals, the CLA-119 walk-forward distance table.

Two limits on the book tests should be read before the tables. The DraftKings close is captured about 5 minutes before the tip, while the median Kalshi quote in the totals panel is 53 minutes before the tip, so the book number is the later one and the comparison favours the book. Team orientation was inferred from the event code; it agrees with the recorded result on 98.2% of moneyline legs and 99.0% of spread legs, and the mismatches were left in.

---

## 4. Results

### 4.1 Price-band curve (R1, R2)

Tight tracked legs, Dec 3–26, all three tracked sports pooled. "Taker" buys at the ask, "maker" assumes a fill at the bid with no adverse selection, which is an upper bound.

| Side | Ask band | Legs | Hit % | Ask | Bid | Taker pp | Maker pp (upper bound) | Taker return % |
|---|---|---|---|---|---|---|---|---|
| NO | 30–50c | 124 | 51.6 | 43.6 | 42.3 | +8.0 | +9.3 | +18.6 |
| NO | 50–60c | 303 | 54.1 | 55.4 | 54.2 | −1.3 | −0.1 | −2.6 |
| NO | 60–70c | 1,118 | 64.1 | 65.3 | 63.9 | −1.2 | +0.2 | −1.7 |
| NO | 70–80c | 3,625 | 75.8 | 74.8 | 73.1 | +1.1 | +2.7 | +1.4 |
| NO | 80–90c | 6,163 | 84.4 | 85.0 | 83.3 | −0.6 | +1.1 | −0.7 |
| NO | 90–95c | 4,171 | 91.8 | 92.0 | 90.1 | −0.2 | +1.7 | −0.3 |
| NO | 95–98c | 2,225 | 94.6 | 96.0 | 93.8 | −1.4 | +0.8 | −1.5 |
| NO | 98c+ | 1,645 | 97.1 | 98.5 | 95.9 | −1.3 | +1.2 | −1.4 |
| YES | 30–50c | 153 | 44.4 | 43.9 | 42.6 | +0.5 | +1.9 | +0.5 |
| YES | 50–60c | 329 | 54.7 | 55.2 | 53.9 | −0.5 | +0.8 | −1.0 |
| YES | 60–70c | 763 | 66.4 | 65.0 | 63.6 | +1.4 | +2.9 | +2.2 |
| YES | 70–80c | 2,753 | 74.4 | 74.7 | 73.1 | −0.3 | +1.4 | −0.4 |
| YES | 80–90c | 3,295 | 83.7 | 84.7 | 82.8 | −1.0 | +0.9 | −1.1 |
| YES | 90–95c | 2,049 | 90.8 | 92.0 | 90.0 | −1.2 | +0.8 | −1.3 |
| YES | 95–98c | 690 | 94.9 | 95.9 | 93.5 | −0.9 | +1.4 | −1.0 |
| YES | 98c+ | 349 | 99.1 | 98.5 | 96.3 | +0.7 | +2.8 | +0.7 |

The 50–70c band holds 2,513 legs and runs −0.3 pp against the ask pooled. By sport and window (against ask, date-clustered SE of the mid residual in brackets):

| Sport | Side | Earlier window | Later window |
|---|---|---|---|
| NBA | NO | −0.8 (2.8), 245 legs | −0.5 (3.2), 333 legs |
| NBA | YES | +1.9 (4.1), 85 | −1.3 (7.5), 99 |
| NCAAB | NO | −4.0 (2.2), 357 | +3.1 (5.5), 219 |
| NCAAB | YES | −0.7 (2.3), 547 | +3.5 (2.8), 355 |
| NHL | NO | −7.8 (3.8), 159 | −0.2 (4.8), 40 |

No cell keeps its sign with a margin above one standard error. The wallet's +15% and +31% returns in this band do not appear on Kalshi legs in our sports; the best pooled row is +2.2%.

Placed legs agree. Unique placed legs at 50–70c: standard YES 367 legs, 63.8% against a 60.9c ask (+2.9, SE 2.4); NO 97 legs, 66.0% against 64.1c (+1.8, SE 2.6). Both are positive and both are inside noise.

### 4.2 Longshots are a spread cost, not a pricing bias (R2 and the Becker 5c figure)

Each tracked leg has an opposite side. For legs with a mid of 50c or more, the table prices that opposite longshot at its own mid, at the taker price (one minus our bid) and at the maker price (one minus our ask).

| Longshot side | Mid band | Legs | Win % | Mid | Against mid (SE) | Taker price | Taker return % | Maker return % (upper bound) |
|---|---|---|---|---|---|---|---|---|
| YES | 1–3c | 807 | 2.85 | 2.22 | +0.63 (0.79) | 3.24 | −11.9 | +138.3 |
| YES | 3–7c | 3,264 | 4.69 | 4.72 | −0.04 (0.33) | 5.87 | −20.2 | +31.1 |
| YES | 7–10c | 2,976 | 7.86 | 8.47 | −0.60 (0.44) | 9.48 | −17.1 | +5.6 |
| YES | 10–20c | 6,613 | 14.35 | 14.69 | −0.34 (0.45) | 15.58 | −7.9 | +4.0 |
| YES | 20–30c | 3,780 | 23.28 | 24.83 | −1.55 (0.97) | 25.64 | −9.2 | −3.1 |
| YES | 30–50c | 1,794 | 35.73 | 35.84 | −0.11 (1.09) | 36.61 | −2.4 | +1.9 |
| NO | 1–3c | 209 | 0.96 | 2.06 | −1.11 (0.60) | 2.78 | −65.6 | −29.1 |
| NO | 3–7c | 903 | 4.76 | 5.08 | −0.32 (0.68) | 6.19 | −23.1 | +20.1 |
| NO | 7–10c | 1,483 | 8.50 | 8.53 | −0.03 (0.77) | 9.61 | −11.6 | +14.0 |
| NO | 10–20c | 3,416 | 15.22 | 15.01 | +0.21 (0.65) | 15.96 | −4.6 | +8.3 |
| NO | 20–30c | 2,862 | 24.46 | 25.03 | −0.57 (0.70) | 25.86 | −5.4 | +1.0 |
| NO | 30–50c | 1,334 | 35.46 | 36.84 | −1.38 (1.49) | 37.61 | −5.7 | −1.7 |

Reading:

- A taker who buys below 30c loses 5% to 66% of stake in every row. The "below 30c loses" rule holds as a description.
- At the mid there is no longshot bias: YES longshots priced 3–7c won 4.69% against a 4.72c mid. Becker's 5c contracts winning 4.18% is a 0.8 pp deficit across all Kalshi categories; on our sports the deficit at the mid is 0.04 pp (SE 0.33). The loss is the spread.
- Our tickets already sit on the other side: 12 of 7,670 unique placed legs were asked below 30c.
- The maker column cannot be turned into a claim. It assumes every resting order fills at random. FBQ-217 measured the real thing in the 45–80c zone and found filled resting orders 1.6–2.0% worse than taking. Combo tickets are bought by RFQ, so we are the taker by construction.

### 4.3 NO against YES at 90c+ (R4)

Tight legs asked 90c or more. Against mid, date-clustered SE in brackets.

| Sport | Side | Earlier (Dec 3–14) | Later (Dec 15–25) | Holdout (Dec 26) |
|---|---|---|---|---|
| NBA | NO | 1,349 legs, 92.1% vs 93.7c ask, −0.7 (0.6) | 1,653 legs, 93.9% vs 93.8c, +1.0 (0.7) | 216 legs, 94.4% vs 93.8c, +1.6 |
| NBA | YES | 457, 91.7% vs 92.4c, 0.0 (1.1) | 645, 91.5% vs 92.5c, −0.2 (0.7) | 87, 92.0% vs 92.6c, +0.3 |
| NCAAB | NO | 2,540, 94.4% vs 95.3c, +0.5 (0.4) | 1,587, 93.9% vs 95.4c, −0.4 (1.0) | none |
| NCAAB | YES | 1,136, 93.1% vs 94.2c, +0.2 (1.3) | 763, 93.6% vs 94.4c, +0.2 (2.0) | none |
| NHL | NO | 484, 90.9% vs 92.4c, −0.5 (1.0) | 113, 94.7% vs 92.9c, +2.7 (2.9) | 99, 97.0% vs 93.0c, +4.9 |

The NBA NO-minus-YES gap is −0.7 pp in the earlier window and +1.2 in the later one. NCAAB is +0.3 then −0.6. A tilt fitted on the earlier window would have leaned toward YES in NBA, and the later window then favoured NO.

Walk-forward test. For each slate after the first three, each side gets an offset equal to the shrunk mean of (result − mid) on earlier slates, `sum / (n + 200)`. The corrected probability is scored against the plain mid on the same legs.

| Sport | Test legs | Slates | Brier, mid | Brier, mid + side offset | Difference (SE) | Slates improved | Offset range, pp |
|---|---|---|---|---|---|---|---|
| NBA | 4,128 | 15 | 0.06689 | 0.06694 | +0.00004 (0.00002) | 5 of 15 | NO −0.6 to +0.3; YES −0.2 to +1.0 |
| NCAAB | 4,809 | 17 | 0.05345 | 0.05355 | +0.00010 (0.00006) | 9 of 17 | NO −0.1 to +0.6; YES −1.5 to +0.9 |
| NHL (NO only) | 513 | 12 | 0.06388 | 0.06400 | +0.00012 (0.00016) | 6 of 12 | −1.2 to +0.2 |

The side offset is worse than the mid in all three sports. This matches XRES-026 and the CLA-174 and CLA-188 nulls, with the Dec 26 holdout added.

Sixteen-leg selection, one leg per game, ranked by mid, Dec 8–25 slates:

| Universe | Side filter | Slates | Legs | Hit % | Misses | Mean mid | All-hit slates |
|---|---|---|---|---|---|---|---|
| NBA + NHL + NCAAB | any | 15 | 220 | 97.7 | 5 | 97.4 | 10 |
| NBA + NHL + NCAAB | NO only | 15 | 215 | 96.7 | 7 | 96.7 | 10 |
| NBA + NHL + NCAAB | YES only | 15 | 217 | 97.2 | 6 | 96.1 | 10 |
| NBA + NHL | any | 13 | 129 | 93.8 | 8 | 96.0 | 6 |
| NBA + NHL | NO only | 13 | 129 | 93.8 | 8 | 95.9 | 6 |
| NBA + NHL | YES only | 12 | 86 | 96.5 | 3 | 95.2 | 9 |

Restricting to NO adds two misses on the full universe and changes nothing on NBA plus NHL. The YES-only NBA plus NHL row has a third fewer legs per slate, so its nine clean slates are shorter tickets and not a better selector.

### 4.4 Sportsbook probability minus Kalshi price (R3)

All NCAAB, the only sport with Kalshi game-line legs and a readable book close on disk. Edge = book probability − ask.

| Market | Bucket | Legs | Hit % | Ask | Mid | Book | Against ask | Against mid (SE) | Against book | Brier mid | Brier book |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Moneyline | all | 381 | 78.5 | 79.3 | 78.8 | 77.0 | −0.8 | −0.3 | +1.5 | 0.1418 | 0.1468 |
| Moneyline | edge ≥ +3 | 4 | 100 | 54.0 | 53.4 | 63.0 | — | — | — | — | — |
| Moneyline | edge ≤ −3 | 36 | 80.6 | 83.3 | 82.7 | 72.4 | −2.7 | −2.1 | +8.1 | 0.1348 | 0.1938 |
| Spread | all | 5,350 | 84.7 | 85.3 | 84.4 | 84.2 | −0.6 | +0.3 (0.6) | +0.6 | 0.1096 | 0.1118 |
| Spread | edge ≥ +3 | 317 | 67.8 | 70.7 | 70.0 | 76.7 | −2.8 | −2.2 (4.8) | −8.9 | 0.2055 | 0.2162 |
| Spread | within ±3 | 4,187 | 87.3 | 87.7 | 86.8 | 86.9 | −0.3 | +0.6 (0.6) | +0.4 | 0.0939 | 0.0939 |
| Spread | edge ≤ −3 | 846 | 78.3 | 79.2 | 78.3 | 73.3 | −0.9 | 0.0 (1.7) | +5.0 | 0.1516 | 0.1611 |
| Total | all | 6,137 | 83.2 | 83.9 | 82.8 | 82.5 | −0.7 | +0.4 (0.6) | +0.7 | 0.1294 | 0.1291 |
| Total | edge ≥ +3 | 81 | 69.1 | 73.4 | 72.5 | 77.6 | −4.2 | −3.4 (8.2) | −8.4 | 0.1982 | 0.2043 |
| Total | within ±3 | 4,999 | 84.0 | 84.2 | 83.1 | 83.3 | −0.2 | +0.9 (0.9) | +0.8 | 0.1260 | 0.1255 |
| Total | edge ≤ −3 | 1,057 | 80.3 | 83.3 | 82.0 | 79.3 | −3.0 | −1.7 (2.3) | +1.1 | 0.1406 | 0.1404 |

The moneyline rows have no slate-date field in the source extract, so no clustered SE is shown for them.

Findings:

1. **The buy rule fails.** Across the three markets it fires on 402 of 11,868 legs (3.4%). Those legs hit 2.8 pp (spreads) and 4.2 pp (totals) under the ask and 8–9 pp under what the book number claimed. On moneylines and spreads, when the book number and the Kalshi price disagree by 3 pp or more in either direction, the Kalshi mid is the closer one (the book misses by +8.1 and +5.0 where it is lower and by −8.9 where it is higher, against −2.1, 0.0 and −2.2 for the mid). On totals the book is slightly closer where it is lower (+1.1 against −1.7) and much further off where it is higher (−8.4 against −3.4).
2. **It is unstable by window.** Spreads: −6.8 pp against the ask on 202 legs through Dec 13, then +4.1 on 115 legs after (SE about 6–7). Totals: −7.9 on 53, then +2.6 on 28.
3. **The mid beats the book overall** on moneylines (Brier 0.1418 against 0.1468) and spreads (0.1096 against 0.1118), and ties it on totals (0.1294 against 0.1291), even though the book number is captured later.
4. **At 90c+ the buy rule barely exists.** Legs asked 90c+ with edge ≥ +3: 0 moneylines, 18 spreads (14 hits, 77.8% against a 92.3c ask), 2 totals.

At 90c+, the softer "book at or above the ask" filter:

| Market | Filter | Earlier (to Dec 13) | Later (from Dec 14) |
|---|---|---|---|
| Spread | book ≥ ask | 214 legs, 93.5% vs 94.4c, −0.9 | 191 legs, 93.2% vs 94.9c, −1.7 |
| Spread | book < ask | 1,542 legs, 95.4% vs 96.0c, −0.6 | 839 legs, 95.7% vs 96.3c, −0.6 |
| Total | book ≥ ask | 134 legs, 97.0% vs 92.6c, +4.4 | 125 legs, 92.0% vs 92.0c, 0.0 |
| Total | book < ask | 1,598 legs, 91.8% vs 93.9c, −2.1 | 637 legs, 91.5% vs 93.4c, −1.9 |

Nothing for spreads. For totals the gain fades from +4.4 to 0.0, except at the far tail (section 4.5).

A veto in the other direction ("book 3+ pp under the ask") is weak at 90c+: spreads 249 legs, 92.0% against 95.5c (−3.5 against ask, −2.1 against mid, SE 1.6); totals 362 legs, 91.2% against 93.5c (−2.3 against ask, −0.6 against mid, SE 1.4). Against the baseline of −0.7 and −1.6 these are 2.8 and 0.7 pp worse. That is enough for an informational audit line, not for a block.

**Why the rule works for the wallet and not here.** The rule pays when the market price is stale relative to the book. The six-sport tail table from CLA-113 shows the mechanism with a price that is stale by construction (a probability set from the opening line, scored against the refreshed probability from the close). Legs with a stale probability of 0.90+:

| Sport | Refreshed − stale ≥ +3 pp | Within ±3 pp | Refreshed − stale ≤ −3 pp |
|---|---|---|---|
| MLB | 441 legs, 96.4% vs 92.2 stale (+4.2) | 24,234, 93.7% vs 93.7 (+0.1) | 1,076, 89.5% vs 93.1 (−3.6) |
| NBA | 64, 96.9% vs 92.1 (+4.7) | 1,366, 94.1% vs 93.7 (+0.4) | 167, 85.0% vs 92.5 (−7.5) |
| NCAAB | 615, 95.9% vs 91.3 (+4.6) | 10,456, 93.7% vs 93.7 (0.0) | 983, 86.9% vs 92.9 (−6.0) |
| NCAAF | 161, 96.9% vs 92.6 (+4.3) | 960, 95.8% vs 93.9 (+1.9) | 187, 89.3% vs 92.8 (−3.5) |
| NFL | 41, 97.6% vs 92.1 (+5.5) | 116, 92.2% vs 93.7 (−1.5) | 52, 88.5% vs 93.7 (−5.3) |
| NHL | 12, 100% vs 91.6 (+8.4) | 214, 91.6% vs 94.4 (−2.8) | 22, 95.5% vs 95.3 (+0.2) |

This table uses the close to grade a price set at the open, so it has look-ahead built in and is an upper bound, not a tradeable result. It says a real 3 pp gap against a stale price passes through almost one for one. The Kalshi last pregame quote is not stale in that sense: the book disagrees with it by 3 pp on 3.4% of legs, and on those legs the book is the one that is wrong. NFL and NHL cells are too small to read.

Player props (the protected floors and NO ceilings on our tickets) cannot be tested this way. Timestamped sportsbook prop prices sit in a zstd parquet that this runner cannot open, and the pre-bet audit's sharp cache directory did not exist on Dec 26.

### 4.5 Tail-total boosters (R3b)

NCAAB total legs whose rung is 25 or more points from the DraftKings close (790 legs, Dec 3–23).

| Side | Book vs ask | Earlier (to Dec 13) | Later (Dec 14–23) |
|---|---|---|---|
| NO Over | book ≥ ask | 33 of 34, ask 93.6c, +3.4 | 26 of 27, ask 93.3c, +3.0 |
| NO Over | book < ask | 290 of 304, ask 97.3c, −1.9 | 86 of 93, ask 96.3c, −3.8 |
| YES Over | book ≥ ask | 25 of 25, ask 95.2c, +4.8 | 19 of 19, ask 95.2c, +4.8 |
| YES Over | book < ask | 188 of 198, ask 96.8c, −1.9 | 86 of 90, ask 96.3c, −0.7 |

Pooled and checked by game:

| Filter | Legs | Games | Hits | Hit % | Ask | Against ask (game-clustered SE) | One leg per game |
|---|---|---|---|---|---|---|---|
| Book ≥ ask | 105 | 84 | 103 | 98.1 | 94.2 | +3.9 (1.4) | 82 of 84, ask 93.9c |
| Book < ask | 685 | 361 | 650 | 94.9 | 96.9 | −2.0 (1.2) | 342 of 361, ask 96.2c |
| Book ≥ ask, ask 93–96c | 82 | 68 | 80 | 97.6 | 93.9 | +3.7 (1.7) | 66 of 68 |
| Book < ask, ask 93–96c | 291 | 227 | 275 | 94.5 | 95.3 | −0.8 (1.4) | 214 of 227 |

Inside the same ask band the gap is 4.5 pp with a standard error near 2.2, so z is about 2.0. Four reasons it stays in shadow:

1. It is one positive cell out of roughly fifteen splits run on the totals panel; a z of 2 is expected by chance at that count.
2. The book number is about 48 minutes later than the Kalshi quote at the median. A live version must use the book line stamped at or before the quote, and the gain may shrink.
3. Two misses decide the kept set. Four misses instead of two would put it at 96.2% against a 94.2c ask.
4. NCAAB legs are blocked on Kalshi tickets today (`research/preflight/prebet_audit.py:1093`, check `zero_ncaab_on_kalshi`). The lead is only useful if it carries to NBA, NHL, NFL, NCAAF or MLB tail totals, where no Kalshi tail-total quotes with a matching book close are on disk.

What it does not contradict: CLA-119 found distance from the close alone matches the Kalshi mid on Brier. The new part is conditioning on the ask being cheap relative to that table.

### 4.6 Protected floors and NO ceilings on placed tickets

Unique placed legs, Sep 23–Dec 25, against the ask (date-clustered SE).

| Class | 50–70c | 70–90c | 90–95c | 95c+ |
|---|---|---|---|---|
| `*PROT` YES floors | 2 legs | 312 legs, 76.6% vs 83.6c, −7.0 (1.1) | 199 legs, 83.9% vs 92.0c, −8.1 (0.6) | 67 legs, 98.5% vs 96.7c, +1.8 (1.4) |
| Standard YES | 367, 63.8% vs 60.9c, +2.9 (2.4) | 1,482, 82.2% vs 82.1c, +0.1 (1.1) | 716, 90.8% vs 92.0c, −1.2 (1.3) | 171, 96.5% vs 96.0c, +0.5 (1.4) |
| NO ceilings | 97, 66.0% vs 64.1c, +1.8 (2.6) | 2,361, 83.4% vs 83.6c, −0.3 (0.8) | 1,448, 92.5% vs 92.1c, +0.4 (0.7) | 404, 96.0% vs 96.4c, −0.4 (0.6) |

The `*PROT` rows cover only 5 to 7 slate dates, so they describe a short stretch and agree with CLA-178 and CLA-184: protected floors under 96c ran well under their ask, and those at 96c+ held. None of the trader rules addresses this. The band rule would move protected floors *down* to 50–70c, where two placed legs exist and the 70–90c row is already −7.0 pp.

Model conviction (model probability minus ask) on unique placed legs asked 90c+:

| Class | Window | Model below ask | Model 0–3 pp above | Model 3+ pp above |
|---|---|---|---|---|
| NO ceilings | to Dec 14 | 615 legs, +0.8 (1.1) | 146, +1.0 (1.4) | 61, +1.9 (2.3) |
| NO ceilings | Dec 15–25 | 376, −0.5 (1.3) | 153, −0.1 (1.7) | 11, −1.3 |
| `*PROT` YES | Dec 15–25 | 195, −5.0 (0.5) | 33, −8.2 (1.0) | 4 legs |
| Standard YES | to Dec 14 | 362, +0.3 (1.5) | 120, −0.6 (3.1) | 36, −9.1 (10.4) |
| Standard YES | Dec 15–25 | 96, −3.4 (4.1) | 55, +0.6 (3.4) | 2 legs |

The NO-ceiling row looked mildly ordered in the earlier window (+0.8, +1.0, +1.9) and lost the order in the later one (−0.5, −0.1, −1.3). Using our own model as the "sharp" number in the Swisstony rule does not select better legs.

### 4.7 Conviction-weighted stakes (R5)

- 528 graded tickets, $1,295.36 staked. Median ticket $1.40, 75th percentile $2.45, 90th $4.98, 95th $8.88, largest $49.95.
- The top 5% of tickets (27) hold $387, or 29.9% of dollars. The wallet's figure is 51.5%.
- Ticket-legs asked 90c+: equal-weighted hit rate 91.5% against a 92.9c ask; dollar-weighted 91.5% against 92.9c. Our dollars carried no information either way.
- By ticket stake (ticket-legs at 90c+, against ask): $1.05 or less, 1,952 legs, −2.0 (SE 1.2); $1.05–$2.60, 2,895 legs, −1.0 (0.7); $2.60–$5.50, 442 legs, −1.2 (0.3). No ticket above $5.50 carried a priced 90c+ leg.
- All placed legs at any price, by model minus ask:

| Window | Model below ask | 0–3 pp above | 3+ pp above |
|---|---|---|---|
| to Dec 14 | 1,996 legs, 87.7% vs 86.9c, +0.9 (0.7) | 942, 82.9% vs 83.5c, −0.6 (1.3) | 737, 78.4% vs 79.3c, −0.8 (2.5) |
| Dec 15–25 | 1,042, 88.9% vs 90.6c, −1.8 (1.2) | 627, 89.5% vs 87.7c, +1.8 (1.2) | 92, 77.2% vs 80.4c, −3.2 (2.2) |

A conviction-weighted scheme would have moved dollars toward the right-hand column, which is the weakest column in both windows. Fractional Kelly needs an edge estimate that is right on average, and FBQ-778 already measured the slope of realized hit rate on our model's edge at 0.49. Flat dollar stakes stay.

### 4.8 Dabble 16-leg slips

Graded unique Dabble legs with a Dabble no-vig probability (565 of 962).

| Dabble no-vig band | Legs | Dates | Hit % | Mean no-vig | Difference |
|---|---|---|---|---|---|
| under 50% | 11 | 3 | 45.5 | 47.2 | −1.7 |
| 50–60% | 168 | 12 | 59.5 | 55.1 | +4.4 |
| 60–70% | 182 | 16 | 65.4 | 64.3 | +1.1 |
| 70–80% | 105 | 16 | 76.2 | 76.5 | −0.3 |
| 80%+ | 99 | 11 | 91.9 | 87.7 | +4.2 |

- **Band rule.** Legs in the 50–70% band hit 62.6% (350 legs). Sixteen of them all hit about 0.06% of the time; sixteen legs at the 80%+ band's 91.9% all hit 25.9% of the time. A slip that must be exactly 16 legs cannot use a 50–70% entry band.
- **Edge rule.** Sharp-book and Dabble prices exist together on 62 legs over 3 dates. One leg had the sharp number 3+ pp above Dabble. Brier is 0.1773 for the sharp number and 0.1779 for Dabble's own no-vig. There is nothing to select on.
- **Conviction.** Legs where the builder's estimate was 3+ pp above Dabble's no-vig: 38 legs, 47.4% against 65.3% (−18.0 pp). The other 448: 72.3% against 69.4% (+3.0). Conviction above the price is a negative signal here, as CLA-088 found.
- **Retail-side bias.** "More" legs ran +4.9 pp against no-vig (141 legs) and "Less" legs +1.5 (424 legs). A retail bias toward "More" would predict the opposite order.

### 4.9 Combo multiplier efficiency

For a leg with ask `a` and true hit rate `p`, define κ = ln(a) / ln(p): the multiplier credit bought per unit of survival given up. κ = 1 means the leg is fairly priced at the ask; above 1 it adds more multiplier than risk. Measured on unique placed legs:

| Class | 50–70c | 70–90c | 90–95c | 95c+ |
|---|---|---|---|---|
| Standard YES | 1.10 | 1.01 | 0.86 | 1.15 |
| NO ceilings | 1.07 | 0.99 | 1.06 | 0.90 |
| `*PROT` YES | — | 0.67 | 0.48 | 2.22 (67 legs, 1 miss) |

The 50–70c standard YES value moves between 1.02 and 1.20 within one standard error of its hit rate, and the 90–95c NO value between 0.96 and 1.17. The bands are not distinguishable.

At the product of the asks, a 100x ticket needs about 9 legs at 61c, 56 legs at 92c or 126 legs at 96c. Using the measured hit rates and independence, those tickets all hit 1.54%, 1.27% and 0.59% of the time against a fair 1.00%. The difference between the first two is inside the error above, and real RFQ fills pay less than the product of asks above about 20x posted (CLA-176). The band rule therefore offers no measured efficiency gain and would replace 90%+ legs with 60% legs, against the standing priority on leg hit probability.

### 4.10 Probe, then resting cascade (R6)

`CLA-079_scripts/obs.jsonl` holds 505 fills, 127 quotes and 40 GB-145 rows. Of these, 136 requests received two or more quotes; the median second-best quote is 11.1% worse than the best and the median worst quote 3.5 times the best. Of 117 fills with a quote list, 116 took the best quote. No combo ticker appears in two quote rows at different times, so the file cannot show whether a small first request improves the price of a later, larger one. The twelve Nov 29 `probe*` rows are single requests.

Research workers may not send RFQs, so this stays untested. Section 5.5 gives the experiment an authorised operator could run.

---

## 5. Implementable output

Everything in this section is shadow only. Nothing changes a pick, a stake or a gate.

### 5.1 Feature definitions

| Field | Definition | Source at decision time |
|---|---|---|
| `tt_band` | Ask band of our side: `lt30`, `30-50`, `50-70`, `70-90`, `90-95`, `95+` | Kalshi quote |
| `tt_side_no` | 1 if our side is NO | ticket leg |
| `tt_mid` | (bid + ask) / 2 of our side; null if no bid | Kalshi quote |
| `tt_width` | ask − bid | Kalshi quote |
| `tt_book_fair` | Book-derived probability of our side: no-vig moneyline; empirical residual share for spreads; distance table for totals. Residual pools use games strictly before the slate date | book line stamped at or before the Kalshi quote |
| `tt_book_age_min` | Kalshi quote time − book line time, in minutes; must be ≥ 0 | timestamps |
| `tt_edge_pp` | 100 × (`tt_book_fair` − ask) | derived |
| `tt_edge_buy` | `tt_edge_pp` ≥ 3 | derived |
| `tt_book_agree` | `tt_book_fair` ≥ ask | derived |
| `tt_book_disagree` | `tt_edge_pp` ≤ −3 | derived |
| `tt_conviction_pp` | 100 × (model probability − ask) | model snapshot |
| `tt_tail25` | total leg with rung 25+ points from the book total (NCAAB scale; other sports use the CLA-084/085/086 distance units) | book line |

Thresholds are fixed at the values tested here: 3 pp for the edge flags, 0 for agreement, 5c for a tight quote, 25 points for the NCAAB tail.

### 5.2 Prototype (Python, not executed in this run)

Saved as `research/claude_architect/reports/CLA-195_scripts/cla195_top_trader_shadow.py`. Python is refused in this runner, so the file has never run; its first test is to reproduce the section 4.5 pooled row (105 legs, 103 hits) from `CLA-119_scripts/kal_tot2.jsonl`.

```python
from bisect import bisect_left, bisect_right

def band(ask):
    for hi, name in ((0.30, "lt30"), (0.50, "30-50"), (0.70, "50-70"),
                     (0.90, "70-90"), (0.95, "90-95")):
        if ask < hi:
            return name
    return "95+"

def spread_fair(resid_sorted, thr, home_spread_close, team_is_home):
    """P(team wins by more than thr). resid = home margin + closing home spread,
    from games strictly before the slate date."""
    n = len(resid_sorted)
    if team_is_home:
        return 1.0 - bisect_right(resid_sorted, thr + home_spread_close) / n
    return bisect_left(resid_sorted, home_spread_close - thr) / n

def tt_fields(leg, book_fair=None, book_ts=None, model_p=None):
    """leg: dict(ask, bid, side, quote_ts, leg_class, dist_pts). Returns shadow fields."""
    ask, bid = leg["ask"], leg.get("bid")
    out = {
        "tt_band": band(ask),
        "tt_side_no": int(leg["side"] == "no"),
        "tt_mid": None if bid is None else (ask + bid) / 2.0,
        "tt_width": None if bid is None else ask - bid,
        "tt_book_fair": None, "tt_book_age_min": None, "tt_edge_pp": None,
        "tt_edge_buy": None, "tt_book_agree": None, "tt_book_disagree": None,
        "tt_conviction_pp": None if model_p is None else 100.0 * (model_p - ask),
        "tt_tail25": int(abs(leg.get("dist_pts") or 0) >= 25),
        "decision_effect": "none",
    }
    if book_fair is not None and book_ts is not None:
        age = (leg["quote_ts"] - book_ts) / 60.0
        if age >= 0:                      # never use a book line newer than the quote
            edge = 100.0 * (book_fair - ask)
            out.update(tt_book_fair=book_fair, tt_book_age_min=age, tt_edge_pp=edge,
                       tt_edge_buy=int(edge >= 3.0), tt_book_agree=int(edge >= 0.0),
                       tt_book_disagree=int(edge <= -3.0))
    return out

def score(rows, flag, ref="ask"):
    """Hit minus reference for flagged rows, with a game-clustered standard error."""
    sel = [r for r in rows if r.get(flag) == 1 and r.get("result") in (0, 1)]
    if not sel:
        return None
    mu = sum(r["result"] - r[ref] for r in sel) / len(sel)
    by_game = {}
    for r in sel:
        by_game[r["game_id"]] = by_game.get(r["game_id"], 0.0) + (r["result"] - r[ref] - mu)
    g = len(by_game)
    se = ((sum(v * v for v in by_game.values()) * g / max(g - 1, 1)) ** 0.5) / len(sel)
    return {"n": len(sel), "games": g, "diff_pp": 100 * mu, "se_pp": 100 * se}
```

### 5.3 Shadow-output schema

One JSON line per candidate leg per build, appended to `research/claude_architect/reports/CLA-195_scripts/shadow/tt_shadow_<slate_date>.jsonl` (or wherever the owner prefers; the path is a suggestion).

```json
{
  "schema": "cla195.tt_shadow.v1",
  "built_ts_utc": "2026-12-28T01:15:00Z",
  "slate_date": "2026-12-27",
  "venue": "kalshi",
  "sport": "nba",
  "game_id": "401910201",
  "ticker": "KXNBATOTAL-26DEC27BOSNYK-T250",
  "side": "no",
  "leg_class": "tail_total",
  "ask": 0.94, "bid": 0.92, "quote_ts_utc": "2026-12-28T00:58:11Z",
  "tt_band": "90-95", "tt_side_no": 1, "tt_mid": 0.93, "tt_width": 0.02,
  "tt_book_fair": 0.951, "tt_book_src": "draftkings_total_distance_table",
  "tt_book_ts_utc": "2026-12-28T00:55:40Z", "tt_book_age_min": 2.5,
  "tt_edge_pp": 1.1, "tt_edge_buy": 0, "tt_book_agree": 1, "tt_book_disagree": 0,
  "tt_conviction_pp": -0.6, "tt_tail25": 1,
  "placed": false, "ticket_id": null, "stake_usd": null,
  "decision_effect": "none",
  "result": null, "settled_ts_utc": null
}
```

`leg_class` takes `prot_floor`, `std_yes`, `no_ceiling`, `tail_total`, `alt_spread` or `dabble`. `result` is filled by the grader (1, 0, or null for a void). `decision_effect` is the constant `"none"` until a promotion review changes it.

### 5.4 Promotion criteria

These were written after the tables above were seen, so they are proposals and not a pre-registration. The owner should fix them before the first shadow row is graded.

**`tt_book_agree` on tail totals (the only live candidate).** Promote to a ranking preference (never a block) only if all hold on rows logged after the criteria are fixed:

1. At least 300 flagged legs from at least 150 games and 25 slate dates, with at least 100 flagged legs outside NCAAB.
2. Every row has `tt_book_age_min` ≥ 0.
3. Flagged legs hit at least 2.0 pp above their ask, game-clustered z ≥ 2.5.
4. Inside the 93–96c ask band, flagged legs beat unflagged legs by at least 3.0 pp against the ask.
5. The sign of 3 and 4 holds in each chronological half.

Stop collecting and close the idea if, at 300 flagged legs, the gap in criterion 4 is under 1.0 pp.

**`tt_book_disagree` at 90c+.** Log as an informational line. Consider a warning only if 500 flagged legs run 2.0 pp or more below the mid with z ≥ 2.5. Today it is −2.1 (SE 1.6) on spreads and −0.6 (SE 1.4) on totals.

**`tt_band`, `tt_side_no`, `tt_conviction_pp`, `tt_edge_buy`.** No promotion path. They are logged so the monthly post-mortem can show the rejected rules still fail, and to catch a regime change. Reopen only if a pre-declared 60-day window shows the same sign in both halves with z ≥ 3.

### 5.5 Controlled test for the probe idea (owner-run only)

Not runnable by a research worker. If the owner wants the answer: on one slate, for 20 fixed leg sets, request a quote at $0.10, wait 60 seconds, then request the same leg set at $5.00; for 20 matched leg sets request $5.00 first with no probe. Compare `ln(quote / product of asks)` between arms with a paired test. No orders need to be accepted. At the median fill, one price tick is 4.2% of price (CLA-177), so an effect smaller than that cannot be detected with 20 pairs.

### 5.6 Pre-bet and post-mortem audit hooks

Pre-bet (informational lines only, no new blocks):

- `tt_under30`: any leg asked below 30c. Expected count is zero; 12 of 7,670 historical legs.
- `tt_book_disagree`: book-derived probability 3+ pp under the ask on a 90c+ game-line or tail-total leg.
- `tt_no_bid`: no bid on our side, so no mid exists; `*PROT`, totals and spread series have had no bids on disk (CLA-174), which is why the book comparison matters most there.

Post-mortem (monthly table per `leg_class`):

- Hit rate against ask and mid by `tt_band` and by `tt_side_no`, with game-clustered errors.
- Missed legs by `tt_book_agree` and `tt_book_disagree`.
- Dollar-weighted against equal-weighted hit rate at 90c+, to confirm stakes remain uninformative (91.5% for both today).

---

## 6. Limits

- **Coverage.** Kalshi quotes with results exist for NBA props, NCAAB lines and NHL points over 22 slate dates. NFL, NCAAF and MLB enter only through the synthetic six-sport tail table and through placed legs.
- **Book timing.** The DraftKings close is later than the Kalshi quote in every book test. The buy rule failed despite that advantage; the tail-total lead was found with it and may not survive a same-time book line.
- **Player props.** No readable sportsbook prop prices, so the book-gap rule is untested on protected floors and NO ceilings. The model-conviction tables in 4.6 are the nearest substitute.
- **Maker claims.** No fill data for resting orders; the maker columns are upper bounds.
- **Protected floors.** The 90c+ `*PROT` rows cover five slate dates.
- **Multiple comparisons.** About 60 cells were examined. The one positive cell has z near 2 and is treated as a lead.
- **Orientation.** Home and away were inferred from event codes; 1–2% of legs disagree with the recorded result and were kept.
- **Tools.** All arithmetic was done in `jq`. The Python prototype has not been run.

## 7. Files

- `research/claude_architect/reports/CLA-195_scripts/README.md` — the `jq` programs and check values.
- `research/claude_architect/reports/CLA-195_scripts/cla195_top_trader_shadow.py` — prototype, not executed.
- No new data extracts were written; every table reads the panels listed in section 3.
