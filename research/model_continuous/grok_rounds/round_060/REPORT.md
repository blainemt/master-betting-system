# Round 060 report: are NBA high-alt-line NO legs priced at 85% or more fairly priced, across all 7 NBA stat series? (paper only)
The prereg was committed at 80c93e8f8 on Dec 16 2026 at 4:31 PM PT (git time; the PREREG header says "~4:45 PM", and git is the authoritative time). It went in before any quote was fetched or joined to an outcome. No bets, orders, RFQs or quotes were placed. Only public Kalshi and ESPN GETs were used. No protected DB was opened and no process was touched.

## Step 1–2: held-out checks and daily scoring
- The last finalized date is **Dec 15**. At 4:53 PM PT Dec 16, ESPN showed NBA 7 games in progress and 6 scheduled, NHL 1 in progress and 3 scheduled, and CBB not final.
- heldout_r001 for Dec 10–15 was already scored by round 059 (heldout_2026-12-10_2026-12-15: K=12 0.743 [0.619, 0.852] on 5 dates). Dec 15 adds no eligible date, so nothing new can be scored.
- r003 (window Dec 10–16) and r008 (Dec 11–17) cannot reach a final result until Dec 16 and 17 settle. They were not re-run because there is no new date.
- daily/ already covers Dec 9–15. No settled date is missing a daily folder.

## Counterargument first
- **Most of the shortfall is the spread, not the price itself.** Measured against the NO **mid**, high-alt NO legs are close to fair: ALL −0.51 pp [−1.00, −0.00] and NEW −0.29 pp [−0.87, +0.27]. Measured against the **ask**, they are clearly short. The average NO spread at .85–.97 is 4.4c overall: PTS 2.6c, 3PT 3.5c, AST 3.3c, REB 3.7c, STL 8.4c, BLK 9.6c, PRA 10.9c. So the takeaway is "you pay roughly half the spread on every leg", not "the market misjudges how likely high lines are". A limit buy at the mid would remove most of the gap, except for 3PT, which is about −1.2 pp even at the mid.
- **The ticket price is not the product of leg asks.** Blaine's tickets are Kalshi combos with their own RFQ price. This round prices each leg at the single-market ask. The per-leg gap still compounds the same way, but the dollar value of a real combo is not measured here.
- **Everything is exposed.** PTS and 3PT were already priced in rounds 017–020, so those rows are a re-look. REB, AST, STL, BLK and PRA had never been joined to prices; they are new but still exposed. Dec 15 has only 2 games and is the night that produced the idea, so it is reported but not pooled.
- **One quote per leg, from the 1-minute candle at tip − 5 min** (median age 0.0 h, p90 0.08 h). Round 017 checked this source against tracker asks and matched 12 of 12. A thinly traded market can have a candle close that does not reflect where it would actually fill.
- **Code fix:** the first pass computed quote age with a wrong integer time unit. That only affected the age-sensitivity table, which came out as "all legs". The fix touched the age column only, and the rerun leaves the primary numbers unchanged. The first pass is kept as run_firstpass_agebug.log.

## Counts: exposed vs held-out
| set | legs (.85–.97 NO) | games | dates | status |
|---|---|---|---|---|
| Exposed, Oct 21–Dec 14 (regular season) | 22,002 (NEW 11,965; PTS 4,662; 3PT 5,375) | 381 | 53 | scored |
| Post-idea, Dec 15 | 121 | 2 | 1 | descriptive only |
| Held-out, Dec 16–22 (frozen in PREREG) | 0 | 0 | 0 | games not final |

Raw universe: 106,958 settled markets in the 7 series. Dropped: 4,381 scalar (player did not play), 2,045 with no candle in the 3 h window, 2,426 with no NO offer.

## Primary result (.85–.97 NO ask, exposed; game- and date-clustered bootstrap, 4,000 reps)
| family | legs | games | hit | NO ask | y−ask pp (game CI) | y−ask pp (date CI) | y−mid pp (game CI) |
|---|---|---|---|---|---|---|---|
| REB | 4,145 | 381 | .889 | .911 | −2.19 [−3.12, −1.29] | [−3.11, −1.36] | −0.36 [−1.27, +0.51] |
| AST | 3,696 | 381 | .901 | .916 | −1.53 [−2.45, −0.65] | [−2.48, −0.61] | +0.12 [−0.80, +1.02] |
| STL | 2,109 | 375 | .865 | .909 | −4.32 [−5.88, −2.85] | [−5.94, −2.74] | −0.13 [−1.60, +1.31] |
| BLK | 854 | 319 | .850 | .910 | −5.99 [−8.74, −3.43] | [−8.82, −3.27] | −1.19 [−3.87, +1.27] |
| PRA | 1,161 | 341 | .817 | .882 | −6.46 [−8.88, −4.21] | [−8.93, −3.72] | −1.01 [−3.29, +1.19] |
| PTS (re-look) | 4,662 | 381 | .896 | .911 | −1.56 [−2.45, −0.66] | [−2.46, −0.60] | −0.25 [−1.14, +0.63] |
| 3PT (re-look) | 5,375 | 381 | .887 | .917 | −2.94 [−3.85, −2.03] | [−4.01, −1.88] | −1.21 [−2.08, −0.31] |
| **NEW (5)** | 11,965 | 381 | .879 | .909 | **−3.05 [−3.65, −2.46]** | [−3.76, −2.39] | −0.29 [−0.87, +0.27] |
| **ALL (7)** | 22,002 | 381 | .884 | .911 | **−2.71 [−3.23, −2.19]** | [−3.28, −2.14] | −0.51 [−1.00, −0.01] |

Frozen calls:
- **H1 NEW: NO OVERPRICED at the ask (SUPPORTED−, exposed).**
- **H2 ALL: NO OVERPRICED at the ask (SUPPORTED−, exposed).**
- No family shows NO underpriced. Only 6 of 53 dates have a pooled y−ask above 0.

Bands (ALL), y−ask: .85–.90 −2.98 pp (7,940 legs), .90–.95 −2.03 pp (8,942), .95–.97 −3.47 pp (5,120). The top band is worst for STL (−9.4), BLK (−14.6) and PRA (−14.3): a "96% sure" steals, blocks or PRA NO hit only about 82–86% of the time. PTS and AST at .90–.95 are the closest to fair (−0.66 and −0.90 pp).
Secondary .97–.995: ALL −2.64 pp [−3.27, −2.05], with BLK −9.3, STL −8.5 and PRA −13.0. Even at the mid, ALL is +0.04, so this gap is also spread.

Robustness, ALL y−ask:
- First half of dates −3.40 [−4.18, −2.64]; second half −2.03 [−2.71, −1.33]. The gap is smaller later in the season but still below 0.
- Leaving out a month: Oct −2.42, Nov −2.85, Dec −2.92, all with CI upper bound below 0.
- Dropping quotes older than 1 h removes 6 legs and leaves the numbers the same.
- AST without November: −0.11 [−1.46, +1.20], the only family/sensitivity combination that looks fair.

## H3: tickets (descriptive)
Random tickets from the .85–.97 pool (no player twice, 500 per date, 53 dates):
- K=8: all legs hit 37.8% vs ask product 47.7%, ratio **0.792 [0.746, 0.838]**.
- K=12: 22.7% vs 33.0%, ratio **0.688 [0.627, 0.748]**.
This matches the round 001 held-out shortfall (0.743) and rounds 018–020 (all builds below implied). It comes from the per-leg ask gap compounding: 0.973^12 ≈ 0.72.

## Post-idea Dec 15 (2 games, 121 legs, not pooled)
ALL hit 94.2% vs ask 91.0% (+3.24 pp). PTS 22 of 22, PRA 6 of 6, 3PT 31 of 32. This is the DEN@POR night that cashed OXWOEE. It is one night against 53 exposed dates that run the other way, so it should be read as variance.

## What this means for tickets
- The idea "high-alt NO legs at 85%+ hit more often than the ask implies" is **falsified on exposed data across all 7 NBA series.** They hit **less** often than the ask (−2.7 pp per leg) and about as often as the mid. The legs are not mispriced in Blaine's favor; he pays the spread on each one.
- Least bad: PTS and AST at .90–.95, which are near fair even at the ask.
- Worst: STL, BLK and PRA, which lose 4–6.5 pp per leg at the ask and 9–15 pp in the .95+ band.
- This is exposed evidence, so **no ticket change is made.** The held-out freeze for Dec 16–22 is in the PREREG: PASS only if the ALL-pool y−ask date-CI lower bound is above 0 on at least 5 dates and at least 1,000 legs; FAIL if the point estimate is 0 or below.

Files: fetch_settled.py, fetch_quotes.py, run_r060.py, run.log/results.txt/results.json, supp_spread.log, run_firstpass_agebug.log. The raw settled lists and quotes_*.jsonl are on disk and not committed (they are large, and round 017 did the same).

VERDICT_SUMMARY: NBA high-alt NO legs priced .85–.97 across all 7 stat series (exposed, 22,002 legs/381 games/53 dates) hit BELOW the Kalshi ask: ALL −2.71 pp [game −3.23, −2.19; date −3.28, −2.14], NEW REB/AST/STL/BLK/PRA −3.05 pp [−3.65, −2.46], worst STL −4.3/BLK −6.0/PRA −6.5 (and −9 to −15 pp at .95+), near the mid (ALL y−mid −0.51), so the gap is spread, not a market misjudgment; random K=12 tickets 0.688 [0.627, 0.748] of ask product; Dec 15 (+3.2 pp, 2 games) is one-night variance; idea FALSIFIED (exposed), no held-out yet (Dec 16–22 frozen), no ticket change; confidence: moderate-high on direction (exposed, 53 dates, stable across halves and months), low for any real-combo dollar effect
