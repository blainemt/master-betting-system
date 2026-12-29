# CLA-090: Live sharp-book steam scanner on the Odds API 5M plan — implementation spec and prototype

- **Author:** Claude Architect (Worker 3), 2026-12-26 PT. Research, specification and prototype only.
- **Builds on:** CLA-052 (architecture). This report does not repeat that design; it fixes the parts that were open (thresholds, budget with MLB, the gate interface), measures them, and corrects two things in it (§4.3).
- **Labels:** **[M]** measured in this run; **[V]** read from a repo file; **[C]** computed here from [M]/[V] inputs; **[E]** projection with stated assumptions; **[H]** design choice; **[U]** outside fact not verified in this run.
- **What ran:** `jq`, `grep`, `cat`, `ls` on JSON, JSONL and Python source. The runner refused `python3` and DuckDB, so **no parquet under `data/odds_api_historical` was read** and **the Python prototype was written but not executed**. The detector logic was run in `jq` on the raw snapshot JSON files in `data/odds_api_historical/_probes/`; the Python file must reproduce that output as its first acceptance test (§4.2). Web access is on the pipeline's deny list, so API billing facts come from repo notes.
- **Not touched:** no SQLite database, no production code, no daemon, no API call, no order, no RFQ, no git state. Files written: this report and `research/claude_architect/reports/CLA-090_scripts/` (prototype, expected output, leg panel, programs).

## 0. Read this first

1. **The defect worth gating is a stale probability, and it is measurable.** On 17,183 Kalshi legs scored out of sample (13 slate days, Dec 10–25), the 2,024 legs whose mid fell at least 2c between first and last pregame quote hit **73.8% against a first price of 77.8%: 4.0 pp short (SE 1.5, 395 games)**. A walk-forward adjustment `p_first + β × move`, with β fitted only on earlier days, predicted 74.3%. In the 0.80–0.95 band the shortfall is 4.9 pp (SE 1.7, 925 legs) (§1.3).
2. **The size differs by sport, and the pooled number flatters the case for Kalshi tickets.** NCAAB legs carry most of it (−6.3 pp in the test window) and NCAAB is blocked on Kalshi tickets by the audit. For NBA props the fall-flag costs 2.8 pp in the band (SE 1.4, 707 legs, 97 games). Promotion must pass per sport (§5).
3. **For NBA the production model already moves with the market; a frozen copy of it does not.** NBA legs that fell ≥ 2c hit 3.7 pp below the model probability logged at the first quote (SE 1.4) and 0.1 pp below the one logged at the last quote. So the gate's job is to detect that the ticket's number predates a move and force a refresh, not to second-guess a fresh number. One caveat: the NBA number is never more than 7 pp from the Kalshi mid on 11,914 legs, so it looks tied to the price upstream (§1.4, §1.9).
4. **Multi-book moves pass through to outcomes one for one.** MLB moneylines, six retail books, four out-of-sample seasons: in 3,386 games where at least three books closed ≥ 1 pp off the opening consensus in one direction and the consensus moved ≥ 2 pp, the side moved against won 46.0%, against an opening no-vig price of 49.5% and a closing price of 46.0%. Shortfall 3.5 pp (SE 0.8), present in each of 2022–2025; walk-forward β between 0.74 and 0.95 (§1.6).
5. **A sportsbook move also shows up against Kalshi's first price, but the evidence is weaker and has look-ahead.** NCAAB legs with a DraftKings open-to-close move of ≥ 2 pp against them hit 1.7 pp below their first Kalshi mid (SE 1.5); legs with the move for them hit 4.2 pp above (SE 1.4). The 5.9 pp contrast is 2.9 SE. Kalshi's own mid had absorbed about a third of the book move by its last quote. This is an information test, not a tradable backtest (§1.7).
6. **The pre-bet audit has a ready socket for this and nothing plugged into it.** `research/preflight/prebet_audit.py` accepts `sharp_cache_dir` and `sharp_lookup`. Its cache directory does not exist, the placer calls it with `sharp_mode="offline"`, and player props return UNVERIFIED unless a `sharp_p` is supplied [V][M]. The scanner's first deliverable is therefore two files in the audit's own formats (§3). No audit code change is needed for the first stage.
7. **Credits: 1.0M for this cycle, 2.0M a month afterwards.** The six-sport schedule peaks at 1.50M credits in November (1.72M with the burst cap) and costs 11.9M a year, 20% of the plan. This cycle the harvester may still spend 1,585,724 credits before its ceiling; a 1.0M scanner cap plus CLA-008's 1.36M of follow-up pulls leaves 238,774 spare in the worst case. An interlock that reads `manifest.json` stops scanner props before the harvester's floor can bind (§2.3).
8. **Thresholds.** Steam: ≥ 3 book families moving the same way by ≥ 1.0 pp (lines) or ≥ 1.5 pp (props) inside 5 or 10 minutes, at most one opposing, a sharp book among them or four of any tier, and a consensus move ≥ 2.0 pp. Leg: FLAG at 2.0 pp against at the leg's rung, BLOCK at 4.0 pp (book consensus) or 5c (confirmed Kalshi mid). A one-step Kalshi move needs confirmation: single-step falls of ≥ 2c cost 1.4 pp (SE 1.8), half the cumulative effect (§1.5, §2.5–2.7).
9. **What is not shown.** No sub-5-minute behaviour, no live latency, no prop steam against outcomes, no Dabble stale-line test with enough legs. The detector ran on four snapshots of one game. §6 lists every gap and the stage that closes it.

---

## 1. Evidence measured in this run

### 1.1 The detector on historical snapshot files [M]

Input: the four raw historical event-odds responses on disk for Atlanta–Oklahoma City (tip 2026-12-21 00:10Z), snapshot times 12:05:36Z, 18:05:36Z, 22:05:36Z and 00:00:36Z. Markets: two-sided main lines for points, rebounds, assists and threes. The rule is §2.5 with the prop settings (θ = 1.5 pp, K = 3, at most one opposing, at least four fresh families, sharp mover or four of any tier, consensus ≥ 2.0 pp), applied between consecutive snapshots. Each quote is de-vigged proportionally and restated at the median line of the earlier snapshot using the slopes CLA-052 used (5.3 pp per point, 12.5 per rebound, 16 per assist, 30 per three).

| Interval | Span | Families quoting | Player-markets with ≥ 4 families | Family moves ≥ 1.5 pp (up / down) of all family quotes | Steam events | S1 / S2 / S3 |
|---|---|---:|---:|---|---:|---|
| 12:05Z → 18:05Z | 6 h 00 | 5 → 8 | 36 | 41 (19 / 22) of 145 = 28% | 5 | 5 / 0 / 0 |
| 18:05Z → 22:05Z | 4 h 00 | 8 → 9 | 42 | 66 (29 / 37) of 275 = 24% | 2 | 2 / 0 / 0 |
| 22:05Z → 00:00Z | 1 h 55 | 9 | 42 | 84 (52 / 32) of 299 = 28% | 6 | 4 / 1 / 1 |

The 13 events (full rows in `CLA-090_scripts/expected_events.tsv`):

| Detected at | Player-market | Ref. line | Families with / against / fresh | Consensus before | Move | Severity | Families that did not follow | Retained at T-10m |
|---|---|---:|---|---:|---:|---|---|---:|
| 18:05Z | Kispert rebounds | 3.5 | 4 / 0 / 4 | 0.497 | −2.7 pp | S1 | – | 1.59 |
| 18:05Z | Daniels rebounds | 8.5 | 4 / 0 / 4 | 0.536 | −2.1 pp | S1 | – | 1.68 |
| 18:05Z | Hartenstein rebounds | 11.5 | 4 / 0 / 4 | 0.492 | −3.0 pp | S1 | – | 1.88 |
| 18:05Z | Okongwu threes | 1.5 | 4 / 0 / 4 | 0.621 | −2.1 pp | S1 | – | 0.77 |
| 18:05Z | Gilgeous-Alexander threes | 1.5 | 4 / 0 / 4 | 0.594 | +2.4 pp | S1 | – | 0.38 |
| 22:05Z | Mara rebounds | 8.5 | 4 / 0 / 6 | 0.450 | −3.2 pp | S1 | BetRivers | **−3.27** |
| 22:05Z | Hartenstein rebounds | 11.5 | 5 / 0 / 7 | 0.469 | −2.4 pp | S1 | FanDuel | 1.40 |
| 00:00Z | McCain assists | 2.5 | 3 / 1 / 6 | 0.389 | +2.1 pp | S1 | BetMGM, BetRivers | n/a |
| 00:00Z | Gilgeous-Alexander points | 31.5 | 6 / 0 / 7 | 0.480 | +3.7 pp | S2 | BetRivers | n/a |
| 00:00Z | Mara rebounds | 7.5 | 8 / 0 / 8 | 0.548 | +13.3 pp | S3 | – | n/a |
| 00:00Z | McCain rebounds | 3.5 | 5 / 1 / 6 | 0.405 | +3.4 pp | S1 | Fanatics | n/a |
| 00:00Z | K. Williams rebounds | 4.5 | 6 / 0 / 7 | 0.510 | +3.1 pp | S1 | BetMGM | n/a |
| 00:00Z | McCain threes | 2.5 | 3 / 0 / 8 | 0.518 | −2.4 pp | S1 | Circa, FanDuel | n/a |

"Retained" is `(consensus at T-10m − consensus before) / move`; above 1 means the move continued.

Readings:

- **The rule runs end to end on the stored response format** and finds the events a person would pick out: the eight-of-eight rebounds move (a lineup change) and the star's points line.
- **Six of the seven events with a later snapshot kept their direction** (median retention 1.59). The seventh reversed completely: Mara's rebounds fell 3.2 pp by T-2h and then rose 13.3 pp. One game cannot size a reversal rate; it does show why §2.5 amends an alert when the consensus gives the move back.
- **These windows are 2 to 6 hours long, so the count says nothing about live alert volume.** Over such windows 24–28% of family quotes move ≥ 1.5 pp. If seven families each moved in a given direction 15% of the time independently, three or more would agree 7.4% of the time per direction [C], which is the same order as the 13 events in 120 market-intervals seen here. At multi-hour spacing the quorum alone does not separate news from drift; what does is whether the move persists and whether outcomes follow it, which §1.6 tests on a large sample. The live windows are 5 and 10 minutes, where the single-family move rate is unmeasured (shadow stage, §5).
- **Laggards are the stale-line candidates.** In 7 of 13 events at least one family had not followed. The same comparison, with Kalshi or Dabble in the laggard's seat, is the stale-line test of §2.6.

### 1.2 How far apart books sit when nothing is happening [M]

Featured snapshot 2026-12-20 22:55:36Z, seven pregame NBA games, 243 book quotes from 35 books (US and EU regions). Gap = a book's no-vig home moneyline probability minus the median of Pinnacle, Circa, BetOnline and LowVig.

| Game | Books | Sharp median | Median abs gap | p90 abs gap | Quotes ≥ 2 pp off |
|---|---:|---:|---:|---:|---:|
| Utah @ Cleveland | 34 | 0.731 | 0.48 pp | 1.34 pp | 0 |
| Sacramento @ Miami | 35 | 0.852 | 0.51 pp | 1.25 pp | 1 |
| Oklahoma City @ Atlanta | 34 | 0.502 | 0.80 pp | 2.84 pp | 8 |
| San Antonio @ New Orleans | 35 | 0.219 | 0.47 pp | 1.24 pp | 0 |
| Detroit @ Boston | 35 | 0.758 | 0.64 pp | 2.12 pp | 4 |
| Golden State @ Milwaukee | 35 | 0.405 | 0.69 pp | 1.13 pp | 0 |
| Indiana @ LA Clippers | 35 | 0.373 | 0.41 pp | 1.49 pp | 1 |

Fourteen of 243 quotes (5.8%) sat ≥ 2 pp from the sharp median. Thirteen were EU-region books or MyBookie; one, BetMGM at +3.5 pp and 83 seconds old, belongs to the ten-book set of §2.1. Two consequences: the ten named books are tight enough that a 2 pp move is far outside resting dispersion (median gap under 1 pp), and a *level* gap between one venue and the consensus needs a threshold of at least 3 pp before it means anything. The feed's 35 keys do not include `espnbet`, which the audit lists among its major books [M][V].

### 1.3 Kalshi legs whose price moved against us before placement: walk-forward [M]

**Data.** `research/forward_tracker/log.jsonl` joined to `results.jsonl`: every leg with at least two pregame quotes at a bid-ask spread ≤ 5c and a yes/no result. 25,712 legs, 20 slate dates (Dec 3–25), 907 games. NBA points, rebounds, assists and threes (11,914 legs, 104 games), NCAAB moneyline, spread and total (11,919 legs, 707 games), NHL points (1,879 legs, 96 games). No NFL, NCAAF or MLB legs are in the log. The first quote stands for the price when a leg was selected; the last (median 49 minutes before start) stands for placement. Extract: `CLA-090_scripts/legs_fl.jsonl`.

**Protocol.** Prediction time is the last pregame quote; every input is a quote logged before it. Days are processed in order. For test day D the pass-through β is the least-squares slope of `(hit − first mid)` on `(last mid − first mid)` over all legs from days before D. The first seven days only train. Test window: 13 days, Dec 10–25, 17,183 legs. Three probabilities are scored on each test leg: the first mid (stale), `first + β × move` clipped to [0.01, 0.99] (walk-forward), and the last mid (refreshed). The flag threshold of 2c was fixed in advance from CLA-052 and not tuned. Standard errors are clustered by game.

β by test day: 0.72, 0.80, 0.90, 1.01, 1.06, 1.00, 1.10, 1.05, 1.03, 1.02, 1.03, 1.07, 0.98. After the first three test days it stays between 0.98 and 1.10.

| Test-window set | Legs | Hit rate | Stale (first mid) | Walk-forward | Refreshed (last mid) | Brier: stale / walk-forward / refreshed |
|---|---:|---:|---:|---:|---:|---|
| All legs | 17,183 | 83.3% | 82.7% | 82.8% | 82.8% | 0.1288 / 0.1281 / 0.1280 |
| **Flagged: mid fell ≥ 2c** | 2,024 | **73.8%** | **77.8%** | 74.3% | 74.2% | 0.1831 / 0.1815 / 0.1811 |
| Flagged: fell ≥ 5c | 329 | 65.3% | 73.2% | 65.9% | 65.8% | 0.2274 / 0.2229 / 0.2211 |
| Flagged ≥ 2c, first mid 0.80–0.95 | 925 | 82.1% | 86.9% | 83.7% | 83.6% | 0.1489 / 0.1466 / 0.1464 |
| Flagged ≥ 5c, first mid 0.80–0.95 | 108 | 75.0% | 86.2% | 79.0% | 79.0% | 0.1985 / 0.1901 / 0.1887 |
| Not flagged, first mid 0.80–0.95 | 8,367 | 88.5% | 87.8% | 88.3% | 88.3% | 0.1006 / 0.1005 / 0.1005 |
| Rose ≥ 2c | 2,468 | 81.2% | 77.3% | 80.6% | 80.7% | 0.1470 / 0.1439 / 0.1439 |

Gaps with game-clustered SE (test window): flagged ≥ 2c, hit − stale **−4.0 pp (1.5; 395 games; 1.3 when clustered on the 13 days)**; hit − refreshed −0.4 pp (1.5). Band 0.80–0.95: **−4.9 pp (1.7; 287 games)**; against refreshed −1.6 pp (1.7). Band, fell ≥ 5c: −11.2 pp (5.3; 57 games). Unflagged band legs: +0.6 pp (0.4). Flag frequency: 11.8% of all test legs, 10.0% of band legs, 1.2% of band legs at ≥ 5c.

Calibration of the walk-forward probability, test window:

| Walk-forward probability | Flagged legs: n | Predicted | Hit | All legs: n | Predicted | Hit |
|---|---:|---:|---:|---:|---:|---:|
| under 0.60 | 280 | 51.7% | 54.6% | 711 | 52.0% | 55.4% |
| 0.60–0.70 | 342 | 65.5% | 63.2% | 1,288 | 65.8% | 67.7% |
| 0.70–0.80 | 641 | 74.8% | 75.8% | 3,969 | 75.2% | 76.4% |
| 0.80–0.85 | 329 | 82.7% | 80.6% | 2,621 | 82.6% | 81.3% |
| 0.85–0.90 | 307 | 87.3% | 84.4% | 3,304 | 87.6% | 88.0% |
| 0.90 and over | 125 | 92.1% | 92.0% | 5,290 | 93.9% | 94.1% |

Readings:

- **Among flagged legs the stale price is wrong by the size of the move and the adjusted price is right to within half a point.** That is the whole case for the gate signal.
- **Across all legs the Brier gain is 0.0007 and is not significant** when days are the unit (mean per-day difference stale − walk-forward −0.00004, SE 0.0008; pooled +0.0007). Seven legs in ten do not move. The signal is a targeted correction on about 12% of legs, not a better model.
- **Flagged legs still hit 2.2 and 3.0 pp under the adjusted price in the 0.80–0.85 and 0.85–0.90 bins** (n = 636). Each is inside two SE, so I treat it as a reason for the conservative rule in §2.4 (rises are not credited), not as a finding.

By sport, full 20 dates (fell ≥ 2c; hit − first mid, game-clustered SE):

| Sport | All flagged legs: n (games) | Gap | Band 0.80–0.95: n | Gap | Rose ≥ 2c: n | Gap |
|---|---|---:|---:|---:|---:|---:|
| NBA props | 1,398 (102) | −1.6 pp (1.1) | 707 | **−2.8 pp (1.4)** | 1,746 | +2.4 pp (1.1) |
| NCAAB lines | 1,748 (507) | −4.5 pp (1.8) | 801 | −4.7 pp (2.0) | 1,794 | +4.8 pp (1.3) |
| NHL points | 191 (76) | −2.6 pp (3.3) | 95 | −1.0 pp (3.9) | 68 | +10.9 pp (3.8) |

NBA pass-through is partial outside the band (a 3.6c mean fall, a 1.6 pp shortfall) and nearly full inside it (3.5c, 2.8 pp). NHL is too thin to read. NBA has only 104 games, so its SEs rest on about 100 clusters.

### 1.4 What the move does to the model's number and to leg selection [M]

Hit rate against the production calibrated probability (`cal_p`) logged at the first quote and at the last, legs that fell ≥ 2c:

| Sport | n | cal_p at first quote | cal_p at last quote | Hit | Hit − first cal_p (SE) | Hit − last cal_p (SE) |
|---|---:|---:|---:|---:|---:|---:|
| NBA, all | 1,398 | 81.5% | 77.8% | 78.9% | −2.6 pp (1.1) | +1.1 pp (1.2) |
| NBA, band 0.80–0.95 | 707 | 87.7% | 84.1% | 84.0% | **−3.7 pp (1.4)** | −0.1 pp (1.4) |
| NCAAB, all | 1,748 | 81.4% | 81.4% | 72.5% | −8.8 pp (1.9) | −8.9 pp (1.9) |
| NHL, all | 191 | 83.4% | 81.1% | 78.5% | −4.9 pp (3.3) | −2.6 pp (3.3) |

- **NBA and NHL model probabilities move with the market between first and last quote; NCAAB's does not move at all.** For NBA the refreshed number is calibrated on fallen legs. The harm is a ticket built on the earlier number.
- **Caveat on the NBA row.** NBA `cal_p` is never more than 7 pp from the last Kalshi mid in any of the 11,914 NBA legs (§1.9) [M]. That looks like a cap or an anchor to the price somewhere upstream, which I did not trace. If so, "the model moves with the market" is partly construction, and the NBA model's own view of a fallen leg is not being measured here.
- **A price fall pulls legs into the candidate set.** In the 0.80–0.95 band, legs with a non-negative model edge at the ask (`cal_p − ask ≥ 0`) rise from 416 to 862 of the 1,690 fallers between first and last quote (25% to 51%), while among flat legs the share goes from 29% to 32% and among risers it drops from 37% to 23% [M]. A builder that ranks on edge at the current ask is drawn toward exactly the legs that moved against us. For NBA those selected fallers then hit 85.8% against a refreshed model 84.0% (n = 337, +1.8 pp, SE 2.0), so with a fresh model the selection is harmless; with a frozen one (88.1%) it is not (−2.3 pp, SE 2.0).

### 1.5 One-step moves are weaker evidence than cumulative moves [M]

Last two pregame quotes of each leg with three or more quotes (22,084 legs): median 64 minutes apart, the last a median 49 minutes before start.

| Last-step move of the mid | Legs (games) | Mid before → after | Hit | Hit − before (SE) | Hit − after (SE) |
|---|---|---|---:|---:|---:|
| Fell ≥ 2c | 831 (335) | 0.761 → 0.733 | 74.7% | −1.4 pp (1.8) | +1.5 pp (1.8) |
| Within ±2c | 20,333 (861) | 0.832 → 0.833 | 83.7% | +0.4 pp (0.3) | +0.4 pp (0.3) |
| Rose ≥ 2c | 920 (328) | 0.765 → 0.792 | 79.2% | +2.7 pp (1.7) | 0.0 pp (1.7) |

A single-step fall of 2.9c is followed by a 1.4 pp shortfall, about half pass-through, and it cannot be told from zero or from full. Thin Kalshi books bounce. The gate therefore keys on the cumulative move since the ticket's probability was computed, and requires a one-poll Kalshi move to be confirmed by a second poll or by the book consensus before it counts (§2.7).

### 1.6 Multi-book moves against outcomes: MLB, walk-forward by season [M]

**Data.** `CLA-046_scripts/sbr_clean.jsonl`: 10,453 MLB regular-season games 2021–Aug 2025 with the opening consensus no-vig home probability, the closing consensus, each book's closing probability (median six books; rows with fewer than four are dropped) and the result. The in-game-price filter of CLA-046 is already applied. This is the only multi-book history with outcomes that is readable in this runner, and the only MLB evidence in this report.

**Protocol.** Prediction time is the close; inputs are opening and closing quotes, both before first pitch. Test seasons 2022–2025 (8,648 games); β for each season is fitted on all earlier seasons. Each game is folded onto the side the consensus moved against. A steam event needs at least three books closing ≥ 1 pp from the opening consensus in the direction of the move, at most one book ≥ 1 pp the other way, and a consensus move ≥ 2 pp. Per-book opening prices are not in the file, so each book's move is measured from the common opening consensus; that is a proxy for the per-book rule of §2.5. SEs are plain (one side per game).

| Set (side moved against) | Games | Won | Opening no-vig | Walk-forward | Closing | Won − opening (SE) | Won − closing | Brier: open / walk-forward / close |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| All test games | 8,648 | 47.7% | 49.4% | 47.8% | 47.4% | −1.7 pp (0.5) | +0.3 pp | 0.2412 / 0.2408 / 0.2408 |
| **Steam: quorum and ≥ 2 pp** | 3,386 | **46.0%** | **49.5%** | 46.6% | 46.0% | **−3.5 pp (0.8)** | 0.0 pp | 0.2416 / 0.2405 / 0.2405 |
| S1: 2.0–3.5 pp | 2,156 | 46.8% | 49.2% | 47.0% | 46.6% | −2.5 pp (1.1) | +0.2 pp | 0.2409 / 0.2404 / 0.2404 |
| S2: 3.5–6.0 pp | 1,021 | 44.6% | 49.6% | 45.9% | 45.2% | −5.0 pp (1.5) | −0.6 pp | 0.2407 / 0.2388 / 0.2386 |
| S3: ≥ 6.0 pp | 209 | 45.5% | 51.5% | 45.3% | 44.1% | −6.0 pp (3.5) | +1.4 pp | 0.2536 / 0.2506 / 0.2503 |
| Consensus moved 1–2 pp | 2,311 | 49.1% | 49.0% | 47.8% | 47.6% | +0.1 pp (1.0) | +1.5 pp | 0.2418 / 0.2420 / 0.2420 |
| Consensus moved under 1 pp | 2,921 | 48.6% | 49.4% | 49.0% | 49.0% | −0.9 pp (0.9) | −0.4 pp | 0.2402 / 0.2401 / 0.2401 |

By test season (steam set): 2022 β 0.95, 820 games, −2.9 pp (1.7); 2023 β 0.74, 888, −3.4 pp (1.7); 2024 β 0.83, 939, −4.2 pp (1.6); 2025 β 0.86, 739, −3.2 pp (1.8).

Calibration of the walk-forward probability on the steam set: under 0.35, n = 355, predicted 31.4%, won 28.7%; 0.35–0.45, n = 1,119, 40.7% and 40.8%; 0.45–0.55, n = 1,294, 49.6% and 49.4%; 0.55–0.65, n = 561, 58.9% and 57.4%; 0.65 and over, n = 57, 68.0% and 68.4%.

Readings:

- **A quorum move of ≥ 2 pp is fully informative.** The mean move is 3.5 pp and so is the shortfall against the opening price; nothing is left against the close. The dose-response is monotone across S1, S2, S3.
- **Below 2 pp nothing is detectable** (+0.1 pp at 1–2 pp, SE 1.0). That supports the 2.0 pp consensus floor of §2.5 for the open-to-close horizon.
- **The quorum condition is nearly redundant once the consensus has moved 2 pp** at this horizon: only 30 games had the consensus move without the quorum. The quorum earns its place in short windows where one stale book can drag a median; this file cannot test that.
- **Limits.** Open-to-close is a horizon of many hours, not ten minutes. The books are retail, with no Pinnacle. Moneylines near 50% are not our 0.80–0.95 legs: the result establishes pass-through at the main line, and §2.4 carries it to the rung with the transfer factor from CLA-052 §7.3.

### 1.7 A sportsbook move against Kalshi's first price: NCAAB, information test only [M]

11,919 NCAAB legs in the panel joined on ESPN game id to DraftKings open and close (`CLA-044_scripts/analysis_2027.jsonl`); 10,789 legs in 682 games have both an open and a close. The book move is carried to each leg's own threshold with a normal model (margin SD 11 points, total SD 17.5; moneyline legs use the no-vig probability directly) and signed for the leg's side.

**This test breaks the pre-timestamp rule and is labelled accordingly:** DraftKings' close is later than the last Kalshi quote, and ESPN's "open" is not time-stamped against the first Kalshi quote. It measures whether a book move carries information about a Kalshi leg, as an upper bound. No threshold in §2 is taken from it.

| Book move at the leg's rung | Legs (games) | Mean book move | Mean Kalshi mid move | Hit − first Kalshi mid (SE) | Hit − last Kalshi mid (SE) |
|---|---|---:|---:|---:|---:|
| Against us ≥ 2 pp | 2,733 (538) | −4.6 pp | −1.8c | −1.7 pp (1.5) | +0.1 pp (1.5) |
| Within ±2 pp | 5,733 (643) | 0.0 pp | +0.2c | +0.3 pp (0.7) | +0.1 pp (0.7) |
| For us ≥ 2 pp | 2,323 (531) | +4.6 pp | +1.7c | +4.2 pp (1.4) | +2.5 pp (1.4) |
| Against ≥ 2 pp, first mid 0.80–0.95 | 1,442 (454) | −3.9 pp | −1.4c | −2.5 pp (1.5) | −1.1 pp (1.5) |
| For ≥ 2 pp, first mid 0.80–0.95 | 1,106 (425) | +4.0 pp | +1.1c | +1.3 pp (1.3) | +0.2 pp (1.3) |
| Against ≥ 2 pp, **Kalshi mid moved under 2c** | 1,482 (473) | −3.9 pp | −0.3c | −1.1 pp (1.6) | −0.7 pp (1.6) |
| For ≥ 2 pp, Kalshi mid moved under 2c | 1,339 (463) | +4.0 pp | +0.4c | +2.3 pp (1.6) | +1.9 pp (1.6) |

- The for-minus-against contrast is 5.9 pp (SE about 2.0) on all legs and 3.8 pp (SE 2.0) in the band. The against arm alone is 1.1 SE from zero.
- Kalshi's mid moved 0.33c per 1 pp of book move (regression through the origin, all 10,789 legs). Some of the missing two thirds is the timing mismatch and my transfer scale.
- **The stale-line case (book moved, Kalshi did not) shows a 3.4 pp contrast at 1.5 SE.** It is the right sign and not established. This is the cell the shadow stage must fill, with time-aligned quotes (§5).

### 1.8 Dabble legs [M]

`CLA-055_scripts/legs_graded.jsonl`, recent era with a Dabble no-vig price: 264 graded leg rows on 12 dates (NHL 188, NBA 76; rows are not de-duplicated across slips). Hit rate 63.3%; slip probability 64.2%; raw model 65.5%; Dabble's own no-vig 63.6%. Brier: slip probability 0.2283, raw model 0.2322, Dabble no-vig 0.2269. The 31 rows where the slip probability exceeded Dabble's no-vig by ≥ 3 pp hit 54.8% against 69.6% claimed (binomial SE about 9 pp). There is no time series of Dabble lines after Nov 14 (`data/dabble_board`), so a Dabble stale-line rule cannot be backtested here; §2.6 specifies it and §5 gates it on shadow data.

### 1.9 What the audit's 7 pp disagreement check would do once it has a sharp number [M]

The audit blocks a leg when its calibrated probability and the sharp no-vig probability differ by more than 7 pp (§3.1). No sharp number reaches it today. Using the last Kalshi mid as a stand-in for the sharp consensus on the 25,712-leg panel:

| Sport | Legs | Share with model and mid more than 7 pp apart | Model above mid by > 7 pp: n | Model | Mid | Hit | Hit − model (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA props | 11,914 | 0.0% (none) | 0 | – | – | – | – |
| NHL points | 1,879 | 0.4% | 7 | 65.4% | 56.6% | 57.1% | too few |
| NCAAB lines | 11,919 | 36.6% | 2,672 | 83.1% | 67.5% | 67.5% | −15.7 pp (1.7) |
| All, last mid 0.80–0.95 | – | – | 591 | 95.3% | 85.7% | 84.1% | −11.2 pp (1.8) |

Where the model sits more than 7 pp above the market, the market is right and the model is not: those legs hit at the mid to within 1.6 pp. The existing 7 pp rule is therefore well aimed, and it would essentially never fire on NBA props if the sharp consensus sits near the Kalshi mid. The mid is a stand-in; the true rate depends on how far the book consensus sits from Kalshi, which shadow stage S3 counts.

---

## 2. Implementation spec

### 2.1 Book set [H, aligned to the audit]

One billing group of ten named books, requested with `bookmakers=` (which overrides `regions`; ten books bill as one region, `research/FREE_ODDS_SOURCES.md:241` [V]) and `oddsFormat=decimal` (the format the audit's cache parser expects, `prebet_audit.py:415-416, 519` [V]).

| Tier | Feed keys | Family (counts once in a quorum) | Role |
|---|---|---|---|
| Sharp | `pinnacle` | pinnacle | At least one sharp family must be among the movers on featured lines |
| Sharp | `circasports` | circa | |
| Sharp | `betonlineag`, `lowvig` | betonline | Two keys, one operator [U], one vote |
| Retail | `draftkings`, `fanduel`, `betmgm`, `williamhill_us`, `betrivers`, `fanatics` | one each | Confirm and add quorum |

The sharp tier is the audit's `SHARP_BOOKS` tuple (`prebet_audit.py:72` [V]). The audit's `MAJOR_BOOKS` lists `espnbet`, which was not among the 35 keys the feed returned on Dec 20 [M], and omits `betrivers`, which was. That is a note for the audit's owner; the scanner does not depend on it. Pinnacle is absent from every prop file on disk because those were pulled with `regions=us` (CLA-008 S2 [V]); whether naming it returns props live is probe P2 of CLA-052 and still open. Until it passes, a prop quorum may be met by four families of any tier.

### 2.2 Poll schedule, six sports [H]

Only `basketball_nba`, `americanfootball_nfl`, `icehockey_nhl`, `basketball_ncaab`, `americanfootball_ncaaf` and `baseball_mlb` are ever requested. The sport key is checked against that list before any call is built; a leg from any other sport gets `NON_CORE_SPORT` and no signal.

**Featured lines** (`h2h,spreads,totals`; one call returns every listed event of the sport; 3 credits [V]):

| State of the sport | Trigger | Full profile | Pilot profile |
|---|---|---:|---:|
| HOT | an event inside T-90m, or a draft ticket holds a leg in the sport | 30 s | 60 s |
| ACTIVE | an event inside T-6h | 60 s | 60 s |
| IDLE | an event within 48 h | 5 min | 5 min |
| OFF | none within 48 h | events list hourly (free) | same |

A game day costs 3,960 credits per sport at full profile (6 h hot, 8 h active, 10 h idle) and 2,880 in the pilot; an idle day 864 [C].

**Per-event bundles.** Bundle A is main props (steam detection). Bundle B is alternate ladders (a direct price at our rung). Keys marked † have not appeared in any response on disk.

| Sport | Bundle A (credits per call) | Bundle B (credits per call) |
|---|---|---|
| NBA | `player_points, player_rebounds, player_assists, player_threes, player_points_rebounds_assists` (5) | the four `_alternate` prop ladders, `alternate_spreads, alternate_totals, team_totals`† (7) |
| NHL | `player_points, player_goals, player_assists` (3) | `alternate_spreads, alternate_totals, team_totals`†, `player_points_alternate`† (4) |
| NFL | `player_pass_yds, player_rush_yds, player_reception_yds, player_receptions, player_pass_tds, player_anytime_td, player_pass_completions`† (7) | four `_alternate` prop ladders, `alternate_spreads, alternate_totals, team_totals`† (7) |
| NCAAF | `player_pass_yds, player_rush_yds, player_reception_yds` (3) | `alternate_spreads, alternate_totals` (2) |
| NCAAB | none | `alternate_spreads, alternate_totals` (2), **off unless a watched NCAAB leg exists**: Kalshi NCAAB legs are blocked by the audit (`prebet_audit.py:1093` [V]) and featured lines already cover the game markets |
| MLB | `pitcher_strikeouts, pitcher_outs, batter_hits, batter_total_bases, batter_home_runs` (5; all five keys are in the Sept 2026 probe [M]) | `alternate_spreads, alternate_totals` [M], `pitcher_strikeouts_alternate`† (3) |

| Window before start | NBA, NHL, MLB | NFL, NCAAF | NCAAB when on |
|---|---|---|---|
| T-72h → T-24h | – | A + B hourly (48 polls) | – |
| T-24h → T-6h | A + B every 30 min (36) | same | B every 30 min from T-12h to T-3h (18) |
| T-6h → T-90m | A every 5 min (54), B every 15 min (18) | same | B every 5 min, T-3h → T-30m (30) |
| T-90m → start | A every 60 s (90), B every 5 min (18) | same | B every 60 s from T-30m (30) |
| **Audit-time refresh** | when a draft-ticket intent file appears: one A + B call for each event on the ticket and one featured call per sport, unless the last poll is under 60 s old | | |
| Burst | A + B every 20 s for 5 min after an S2 or S3 event on a watched leg; about 180 credits; at most 40 a day (full) or 9 a day (pilot) | | |

Credits per event before start [C]: NBA 1,404, NHL 828, NFL 2,436, NCAAF 924, NCAAB 156, MLB 1,116. In-play polling is out of scope for this version: the consumer is a pre-placement gate, and CLA-052's in-play tier (139K a month) can be added later without changing anything here.

MLB specifics [H]: windows follow the latest `commence_time` (rain delays; the feed revises it, CLA-008 S9 [V]); when a pitcher market goes missing and reopens (a probable changes) the baseline resets and the move across the gap is labelled `reopen`, not steam; a doubleheader's two events are keyed by event id, never by team and date.

The audit-time refresh is the piece that makes the schedule fit the gate. A 126-leg ticket across eight NBA events costs 8 × 12 + 3 = 99 credits to refresh [C], and it guarantees the audit sees quotes under a minute old instead of whatever the tier cadence last left.

### 2.3 Credit budget and the backfill interlock

**State at 17:40 PT, Dec 26** (`data/odds_api_historical/manifest.json` [V], arithmetic [C]):

| Quantity | Credits |
|---|---:|
| API remaining | 4,184,498 |
| Spent by the harvester (Phase 1 70,772; Phase 2 743,504 so far) | 814,276 |
| Spent outside the harvester (5,000,000 − remaining − harvester) | 1,226 |
| Harvester ceiling (`max_spend`) and floor on API remaining | 2,400,000 and 1,500,000 |
| Harvester may still spend, to its ceiling | 1,585,724 |
| Same, by the sum of its phase caps (250K + 1.0M + 1.15M, Phase 1 closed at 70,772) | 1,406,496 |
| Left for everything else if the harvester reaches its ceiling | 2,598,774 |
| CLA-008 follow-up pulls F0–F6 if all are approved [V] | 1,360,000 |
| **Scanner cap, this cycle** | **1,000,000** |
| Spare after all three in the worst case | 238,774 |

The harvester spent 814,276 credits in about 6.3 hours, roughly 129K an hour [C], so at that rate it finishes its plan within about half a day and the floor stops mattering long before a scanner exists. The interlock below is for later cycles and re-runs. Only 1,226 credits had been used outside the harvester when it started on Dec 26, so the billing cycle most likely began on or just before that date [E]; the reset date and rollover are still [U] (CLA-052 probe P7) and the governor takes the cycle start from config.

**What starving the backfill would mean, exactly.** The harvester stops when API remaining falls under 1.5M. The scanner starves it only by pulling remaining down to that floor while the harvester still has credits to spend. So while `manifest.status == "running"`:

```
backfill_reserve = max_spend − credits_spent_by_harvester          # 1,585,724 today
scanner may call props only if
    x-requests-remaining − cost ≥ 1,500,000 + backfill_reserve + 100,000
```

Today that allows the scanner 998,774 credits while the harvester runs (4,184,498 − 1,585,724 − 1,500,000 − 100,000) [C], which is why the cycle cap is 1.0M. `x-requests-remaining` comes from the scanner's own responses, never from the manifest: at 19:10 PT the manifest still read `running` with its 17:40 figures [M], so it lags by an hour or more. A lagging manifest overstates the reserve, which errs on the safe side. When the manifest status is anything else the reserve is zero and only the cycle cap, the daily allowance and a hard halt at 250,000 remaining apply. Featured polling (3 credits a call; 19,800 a day with five sports on game days at the full profile, 14,400 in the pilot [C]) is exempt from the interlock and stops only at the hard halt.

**Monthly cost of the full six-sport schedule** [C from the event counts below, which are [E] anchored on harvester discovery counts: NBA 78 and NHL 65 events in Dec 15–26, NCAAB 373 in the same days and 5,789 for Nov 2024–Apr 2025, NFL 208 for Sept 1–Dec 14 [V]; MLB 2,430 regular-season games [U]]:

| Month | Events: NBA / NHL / NFL / NCAAB / NCAAF / MLB | Featured | Bundles | Total | With burst cap (216,000) |
|---|---|---:|---:|---:|---:|
| Jan | 225 / 220 / 30 / 1,200 / 8 / 0 | 449,496 | 765,732 | 1,215,228 | 1,431,228 |
| Feb | 170 / 170 / 1 / 1,150 / 0 / 0 | 317,880 | 561,276 | 879,156 | 1,095,156 |
| Mar | 225 / 225 / 0 / 800 / 0 / 80 | 376,560 | 716,280 | 1,092,840 | 1,308,840 |
| Apr | 130 / 150 / 0 / 20 / 0 / 390 | 362,448 | 745,080 | 1,107,528 | 1,323,528 |
| May | 45 / 40 / 0 / 0 / 0 / 420 | 331,128 | 565,020 | 896,148 | 1,112,148 |
| Jun | 8 / 8 / 0 / 0 / 0 / 400 | 204,624 | 464,256 | 668,880 | 884,880 |
| Jul | 0 / 0 / 0 / 0 / 0 / 370 | 110,376 | 412,920 | 523,296 | 739,296 |
| Aug | 0 / 0 / 0 / 0 / 10 / 420 | 138,960 | 477,960 | 616,920 | 832,920 |
| Sep | 0 / 0 / 56 / 0 / 240 / 380 | 248,040 | 782,256 | 1,030,296 | 1,246,296 |
| Oct | 80 / 190 / 62 / 0 / 230 / 40 | 374,112 | 677,832 | 1,051,944 | 1,267,944 |
| **Nov** | 210 / 215 / 60 / 1,150 / 240 / 0 | 483,912 | 1,020,180 | **1,504,092** | **1,720,092** |
| Dec | 205 / 205 / 68 / 950 / 45 / 0 | 493,056 | 812,988 | 1,306,044 | 1,522,044 |
| **Year** | | 3,890,592 | 8,001,780 | **11,892,372** | 14,484,372 |

The year is 19.8% of 60M credits; the peak month is 34% of 5M with every burst used. MLB bundles alone are 413K–469K a month from April to September. Keeping NCAAB bundle B off saves 822,120 credits a year (124,800–187,200 a month from November to March) [C]. Standing caps: **scanner 2.0M a month, backfill and follow-up pulls 2.5M, reserve 0.5M** [H].

**This cycle (about Dec 26–Jan 25)** [C; events NBA 215, NHL 212, NFL 45, NCAAB 1,150, NCAAF 25]:

| Profile | Featured | Bundles | Total |
|---|---:|---:|---:|
| **Pilot: featured at 60 s, bundles for NBA, NHL, NFL only** | 361,440 | 587,016 | **948,456** |
| Full, no bursts | 485,640 | 789,516 | 1,275,156 |
| Full with burst cap | | | 1,491,156 |

The pilot leaves 51,544 credits under the 1.0M cap for audit-time refreshes and bursts (about 9 bursts a day). NCAAF bowls and NCAAB run on featured lines only, which is where their Kalshi and Dabble markets are.

**Governor rules** [H]: reserve the worst-case cost before each call and reconcile to `x-requests-last` after it; daily allowance `min(80,000, 1.25 × remaining cap / days left)`; when the day runs hot shed in this order: bursts, bundle B cadence halved, bundle A before T-90m halved, bundles only for events holding a watched leg; ledger-versus-header drift over 2% in an hour stops bundles and raises `BUDGET_DRIFT`. The prototype's `Governor.allow()` implements the cap, the interlock and the hard halt.

### 2.4 Feature definitions

All probabilities are for **our side** of the leg (a NO leg is the complement). A negative change is a move against us in true hit probability. That is deliberate: a lower Kalshi ask on a leg whose chance has fallen is a better quote and a worse leg, and the standing rule ranks hit probability and calibration above quote EV.

| Feature | Definition |
|---|---|
| `t_ref` | Timestamp of the probability the ticket carries for the leg (`model_generated`, or the candidate snapshot time). If unknown, the time the leg entered the watchlist. Frozen per leg |
| `p_nv_b(t)` | Book b's proportional no-vig probability of our side from its two-way quote: `imp_ours / (imp_ours + imp_other)`, `imp = 1 / decimal` |
| `q_b(t)` | The same restated at the reference line L0 (consensus line at `t_ref`): `p_nv_b + slope × (line_b − L0)`, slope signed for our side. Slopes: the book's own ladder where bundle B is on hand, else the defaults in the prototype (`SLOPE`, `GAME_SLOPE`) |
| fresh | Quote state `open`, provider age ≤ 120 s inside T-90m and ≤ 300 s earlier, market present in the latest poll |
| `c(t)` | Consensus: median of one `q` per fresh family; needs ≥ 4 families |
| `p_book(t)` | Consensus carried to the leg's rung. Basis, in order: `ladder_direct` (rung quoted by ≥ 2 families), `ladder_interp` (logit interpolation between bracketing rungs of one book), `model_transfer` (main-line move × the pass-through φ(z_rung)/φ(0): 0.70 at an 80% rung, 0.58 at 85%, 0.44 at 90%, 0.26 at 95%, CLA-052 §7.3 [C]) |
| `dp_book` | `p_book(now) − p_book(t_ref)` |
| `venue(t)` | Kalshi: mid of our side, `(bid + ask) / 2`, used only at a spread ≤ 5c. Dabble: no-vig probability of the selected side from the board's over and under prices |
| `dp_venue` | `venue(now) − venue(t_ref)` |
| `venue_move_confirmed` | The Kalshi move is seen on two consecutive polls, or `dp_book ≤ −1.0 pp` (§1.5) |
| `absorbed_share` | `dp_venue / dp_book` when `dp_book ≤ −2.0 pp`; 0 when the venue did not move |
| `gap_level` | `venue(now) − p_book(now)`. Reported; no flag under 3 pp (§1.2), and never for `model_transfer` |
| `cons_move`, `speed` | Windowed consensus move of §2.5 and `abs(cons_move) / minutes from the first mover's provider time to detection` |
| `p_adj` | `clip(p_ticket + min(0, 0.85 × dp_book, 1.00 × dp_venue if confirmed), 0.01, 0.99)` |
| `dln_p` | `ln(p_adj / p_ticket)`; the ticket roll-up is the sum over mapped legs |

The two coefficients are the walk-forward pass-throughs: 1.00 for a Kalshi mid move (β 0.98–1.10 once trained, §1.3) and 0.85 for a book consensus move (β 0.74–0.95 across four MLB seasons, mean 0.84, §1.6). Rises are reported and not credited: §1.3 found flagged band legs still short of the adjusted price, and an upward error costs more than a downward one on a long ticket.

### 2.5 Steam definition: size and speed

A steam event fires for (event, market, participant) when all of the following hold inside one window:

| Condition | Featured (`h2h`, `spreads`, `totals`) | Props and ladders |
|---|---|---|
| Speed: window W | 5 minutes | 10 minutes |
| Size per family, `θ` | ≥ 1.0 pp of `q` | ≥ 1.5 pp |
| Families moving the same way, K | ≥ 3 | ≥ 3 |
| Sharp requirement | ≥ 1 sharp family among the movers | ≥ 1 sharp family, **or** ≥ 4 families of any tier |
| Families moving the other way | ≤ 1 | ≤ 1 |
| Fresh families | ≥ 4 | ≥ 4 |
| Size of the consensus move (median over all fresh families, movers or not) | ≥ 2.0 pp | ≥ 2.0 pp |

Severity by consensus move: S1 2.0–3.5 pp, S2 3.5–6.0 pp, S3 ≥ 6.0 pp. A family's move is its member with the largest absolute change. The baseline for each book is the quote in force when the window opened (§4.3). Hygiene is as CLA-052 §6.3: a reopen sets a new baseline; one alert per key and direction per 30 minutes; an alert is amended `reverted=true` if the consensus gives back half the move within 15 minutes; more than 30 alerts in 5 minutes in one sport collapse to one `STORM` record.

What supports the numbers: the 2.0 pp consensus floor is where outcomes start to respond in §1.6 (nothing at 1–2 pp, −2.5 pp at S1, −5.0 at S2, −6.0 at S3); resting dispersion among the ten books is under 1 pp median (§1.2), so a 1.0–1.5 pp family move inside minutes is outside it; the windows are CLA-052's and are **not validated**, because no file on disk has sub-5-minute spacing. Two kinds of record are kept apart: `STEAM` (the windowed rule; drives burst polling and alert priority) and `DRIFT` (cumulative `dp_book` since `t_ref` reaching the leg thresholds with no window firing). The gate consumes the cumulative quantity in both cases, because §1.3 and §1.6 measure cumulative moves and §1.5 shows the short step is the weaker signal.

### 2.6 Stale-line detection on Kalshi and Dabble legs

A leg's venue price is stale when the books have moved and the venue has not. It is the laggard test of §1.1 with the venue in the laggard's seat.

| Venue | Stale when | Output |
|---|---|---|
| Kalshi | `dp_book ≤ −2.0 pp` on fresh quotes from ≥ 4 families **and** `absorbed_share < 0.5` | flag `STALE_VENUE_PRICE` added to `SHARP_MOVED_AGAINST`; the leg's status comes from §2.7 |
| Kalshi, level check | `gap_level ≥ +3.0 pp` (venue richer than a `ladder_direct` or exact featured consensus) with no move on either side | flag `VENUE_RICH_LEVEL`, status FLAG only. The audit's own 7 pp disagreement block is unchanged |
| Dabble, line | consensus line minus Dabble's line, signed against our side, ≥ 0.5 for count stats (rebounds, assists, threes, shots, goals, strikeouts) or ≥ 1.0 for points and yardage-type stats | `STALE_VENUE_PRICE`; `dp_book` is computed at Dabble's line |
| Dabble, price | `dp_book ≤ −2.0 pp` at Dabble's line while Dabble's decimal for the side is unchanged since `t_ref` | same |

Both arms are specified, not validated. §1.7 puts the Kalshi stale case at a 3.4 pp for-minus-against contrast with 1.5 SE and look-ahead; no Dabble line history exists after Nov 14. The flag is therefore shadow-only until §5's gate S2b passes, while `SHARP_MOVED_AGAINST` and `VENUE_MOVED_AGAINST` rest on §1.3 and §1.6.

### 2.7 Leg status and what a consumer may do with it

| Condition (our side) | Flag | Status |
|---|---|---|
| `dp_book ≤ −2.0 pp`, fresh, ≥ 4 families | `SHARP_MOVED_AGAINST` | FLAG |
| `dp_book ≤ −4.0 pp` | same | BLOCK |
| `dp_venue ≤ −2c`, confirmed | `VENUE_MOVED_AGAINST` | FLAG |
| `dp_venue ≤ −5c`, confirmed | same | BLOCK |
| stale conditions of §2.6 | `STALE_VENUE_PRICE` | adds to the above |
| no fresh quote, fewer than 4 families, unmapped event or market | `NO_FRESH_QUOTE` | UNVERIFIED |
| sport outside the six | `NON_CORE_SPORT` | UNVERIFIED, no signal |
| otherwise | – | PASS |

Meaning of each status for the builder (the scanner itself never acts):

- **FLAG = re-price.** Recompute the leg's probability now, or use `p_adj`. §1.4 shows a refreshed NBA number is calibrated; the leg may stay if it still clears its rung's floor at the new probability.
- **BLOCK = replace with a different player.** The replacement keeps the rung class. If the safer ceiling rung is at its exposure cap the builder switches player; it does not drop to a tighter rung of the same player. A YES player prop is replaced by another `*PROT` market, and the ticket keeps Protected Picks enabled; the signal carries `keep_prot=true` so a consumer cannot lose that. A Dabble slip is refilled to exactly 16 legs, never shortened (`dabble_keep_16=true`). Replacement NO legs remain subject to the production NO-leg gate (BP-87).
- **UNVERIFIED = no evidence either way.** It must never be read as PASS. The lookup file omits such legs so the audit reports its own UNVERIFIED.

`PROT` legs are measured on the base market's probability and carry `is_prot=true`; the protection terms are not modelled (CLA-038). The 2.0 and 4.0 pp thresholds bracket CLA-006's 2.7 pp break-even and sit at S1 and above S2 of §1.6 after the rung transfer; 2c and 5c are the bands measured in §1.3.

**Stake.** The scanner sizes nothing. If the owner later lets a roll-up scale a stake, the scale is `exp(dln_p)`: a $10.00 ticket whose legs sum to `dln_p = −0.12` would be worth $8.87 under proportional sizing [C]. That mapping is a separate decision.

**Ticket arithmetic** [C from §1.3]: in the test window unflagged band legs hit 88.45% and flagged ones 82.05%. At a 10% flag rate a 16-leg slip of average band legs has an all-hit probability of 12.5%; with the flagged legs swapped for unflagged ones, 14.0%, a 12.3% relative gain (7.5% for 10 legs). Each swap is worth a factor of 1.078. Only 18.5% of 16-leg slips would carry no flagged leg. These use the long first-to-last gap, so they are upper bounds for a ticket built an hour before placement.

---

## 3. Output signals for the pre-bet audit gate

### 3.1 What the audit reads today [V unless marked]

`research/preflight/prebet_audit.py` (wrapped by `preplacement_gate.audit_ticket_prebet`, called from `fast_parlay_placer.py:453` with `sharp_mode="offline"`):

| Fact | Where | Consequence |
|---|---|---|
| Pillar 2 loads `featured_<sport>.json` from `sharp_cache_dir` (default `research/preflight/sharp_cache`), a blob `{"fetched_at_utc", "payload"}` of decimal-odds featured events | `:375-433` | The scanner can supply this file |
| That directory does not exist as of 18:57 PT | `ls` [M] | On the offline path every game-line leg returns "no sharp-book payload" |
| On the offline path the cache is used at any age; the 30-minute constant governs only the live refresh | `:408-432`; `SHARP_STALE_MIN` appears at `:70, :380` only | A stale file would be trusted. The writer must keep it fresh or remove it |
| Player props, and Dabble legs with a player, return UNVERIFIED unless the leg carries `sharp_no_vig_p` / `sharp_p` or `sharp_lookup` has an entry | `:463-484` | Props need the lookup |
| Spread legs and totals off the main line return "no matching sharp-book market/line" | `:517-540` | Alt lines need the lookup |
| `sharp_lookup` keys tried: ticker, `ticker|side`, `player|stat|line` (normalised name; **no side in the third form**) | `:464-465` | A "more" and a "less" leg on one player, stat and line would share a key. Write one lookup per ticket |
| Hard block when calibrated minus sharp exceeds 7 pp either way | `:1140-1146` | A level from `model_transfer` (uncertain by up to 4 pp at a 92% rung, CLA-052 §5.2) must not be fed into this check |
| The live path requests `regions=us,eu`, 6 credits a call [C] | `:415` | Unneeded once the scanner maintains the cache |
| The placer always refuses a rung whose standing-rules pillar is BLOCK; with `--enforce-audit-pass` (default off) it refuses on **any** audit BLOCK | `fast_parlay_placer.py:682-683, 694-697, 764-765` | A pillar-2 BLOCK is binding whenever that flag is on. Supplying sharp numbers can create such blocks |

### 3.2 Files the scanner writes

All under `research/steam_scanner/out/` (its own tree; tmp file, fsync, rename). Nothing is written into `research/preflight/`.

| File | Format | Consumer |
|---|---|---|
| `sharp_cache/featured_<sport>.json` | exactly the audit's blob: `{"fetched_at_utc": iso, "payload": [events with decimal prices]}`, rewritten every featured poll; **deleted when the last successful poll is older than 5 minutes** | the audit, by passing `sharp_cache_dir=` |
| `lookup/<ticket_id>.sharp_lookup.json` | `{ "<ticker>|<side>": {"sharp_no_vig_p": …, …} }` for Kalshi, `{ "<player>|<stat>|<line>": {…} }` for Dabble; one file per draft ticket | the audit, by passing `sharp_lookup=` |
| `shadow/prebet_signals_YYYY-MM-DD.jsonl` | one row per leg per audit-time refresh, schema below | validation only |
| `tickets/<ticket_id>.steam.json`, `alerts/…`, `state/heartbeat.json`, `ledger/…` | as CLA-052 §9 | operators |

Rules for the lookup: `sharp_no_vig_p` is written only when the basis is `ladder_direct`, `ladder_interp` or an exact featured line, from ≥ 2 families, fresh. For `model_transfer` the entry is omitted (the audit stays UNVERIFIED on the level) and the change signal goes to the shadow file. That keeps an uncertain level away from the 7 pp block.

**Shadow row, `cla090_prebet_signal_v1`:**

```json
{
  "schema": "cla090_prebet_signal_v1",
  "paper_only": true,
  "ticket_id": "D27_EXAMPLE",
  "leg_key": "KXNBAREBPROT-26DEC27CHAATL-ATLDDANIELS5-8|yes",
  "venue": "kalshi",
  "sport": "nba",
  "is_prot": true,
  "ref_ts": "2026-12-27T19:02:11Z",
  "as_of_ts": "2026-12-27T23:41:07Z",
  "p_ticket": 0.874,
  "p_book_ref": 0.861,
  "p_book_now": 0.829,
  "dp_book": -0.032,
  "venue_ref": 0.885,
  "venue_now": 0.875,
  "dp_venue": -0.010,
  "venue_move_confirmed": true,
  "absorbed_share": 0.31,
  "basis": "ladder_direct",
  "n_families": 6,
  "quote_age_s": 41,
  "steam_alert_id": "9f2c41d07ab35e18",
  "steam_severity": "S2",
  "flags": ["SHARP_MOVED_AGAINST", "STALE_VENUE_PRICE"],
  "status": "FLAG",
  "p_adj": 0.8468,
  "dln_p": -0.0316,
  "sharp_no_vig_p": 0.829,
  "replace_hint": null,
  "outcome": null
}
```

Values are illustrative, not observed. `status` uses the audit's four words (PASS, FLAG, BLOCK, UNVERIFIED). `flags` is a closed list: `SHARP_MOVED_AGAINST`, `VENUE_MOVED_AGAINST`, `STALE_VENUE_PRICE`, `VENUE_RICH_LEVEL`, `NO_FRESH_QUOTE`, `NON_CORE_SPORT`. `replace_hint`, present only on BLOCK, is `{"rule": "different_player_same_rung_class", "keep_prot": bool, "dabble_keep_16": bool}`. `outcome` is filled by the grader after settlement and is the only field written later. No field names a price to trade, a size or an order verb.

### 3.3 Wiring, in three steps the owner controls

1. **No code change.** Run the scanner in shadow. Nothing reads its files.
2. **Two arguments.** The audit's caller passes `sharp_cache_dir=<scanner out>/sharp_cache` and `sharp_lookup=<loaded per-ticket file>`. Pillar 2 then verifies game lines and props instead of reporting UNVERIFIED. This is not free of effect: once a sharp number exists the audit's 7 pp check can return BLOCK, and the placer refuses on that verdict when it runs with `--enforce-audit-pass`. §1.9 suggests the check would rarely fire on NBA props and is right when it does, but the first 14 slates should run with receipts compared and that flag off, and every 7 pp block reviewed (gate S3).
3. **One new check** (after gate S2 of §5), proposed for `prebet_audit.py` pillar 2, not written here:

```python
sig = (sharp_lookup or {}).get(f"{tk}|{side}") or {}
st = sig.get("status")
if st in ("FLAG", "BLOCK"):
    ck.add(P2, "sharp_moved_against", st,
           f"{'/'.join(sig.get('flags', []))}: dp_book={sig.get('dp_book')}, "
           f"dp_venue={sig.get('dp_venue')}, p_adj={sig.get('p_adj')}", leg_index=i, ticker=tk)
```

Two further requests for the audit's owner, both from §3.1: check the cache age on the offline path, and add the side to the `player|stat|line` lookup key.

---

## 4. Prototype

### 4.1 Files in `research/claude_architect/reports/CLA-090_scripts/`

| File | Content | Status |
|---|---|---|
| `steam_scanner_proto.py` | Constants (books, families, thresholds, slopes), normalisers for event-odds JSON and the featured parquet layout, `detect_interval` (replay), `detect_window` (live), `leg_signal`, `build_sharp_lookup`, `ticket_rollup`, `Governor` with the backfill interlock, CLI `replay-probe` | **Written, not executed** (the runner refused `python3`) |
| `expected_events.tsv` | The 13 events of §1.1 as produced by the `jq` reference | Measured |
| `legs_fl.jsonl` | 25,712 graded Kalshi legs: first, previous and last pregame quote, model probability at first and last, result | Measured; reusable |
| `README.md` | Every `jq` program behind §1 and §2.3, in run order | Measured |

The prototype imports only the standard library (`pyarrow` lazily, in the optional parquet loader). It contains no HTTP client, reads no environment variable, opens no database and imports nothing from placer, gate or RFQ code. The poller is deliberately absent: it is CLA-052 §12 unchanged, and leaving it out means this file cannot spend a credit.

### 4.2 Acceptance tests before anyone relies on it

1. `replay-probe` on the four snapshot files must print exactly `expected_events.tsv` (command in the file's docstring). This checks normalisation, restatement, family grouping, quorum, consensus and retention against an independent implementation.
2. Parquet replay: load `game_snapshots/sport=nba` with `featured_rows_from_parquet`, group with `featured_quotes`, run `detect_interval(..., slopes=game_slopes("nba"))` over consecutive pregame snapshots of each event; repeat per sport. First outputs to report: single-family move rate per 5-minute step, events per game, retention to the close. This is the test this run could not perform.
3. `leg_signal` unit cases: a 3.2 pp book fall with a 1c venue fall gives FLAG with both flags and `p_adj = p_ticket − 0.0272`; a 4.5 pp fall gives BLOCK with a `replace_hint`; a quote 200 s old inside T-90m gives UNVERIFIED and no `sharp_no_vig_p`; a sport outside the six gives `NON_CORE_SPORT`.
4. `Governor.allow` with today's manifest: a bundle call is refused when remaining is under 3,185,724 + cost and allowed above it; a featured call is allowed down to 250,000.

Core of the leg rule, as written in the prototype:

```python
    fresh = quote_age_s is not None and quote_age_s <= max_age and n_families >= 4
    dp_book = (p_book_now - ref.p_book_ref) if (fresh and p_book_now is not None and
                                                ref.p_book_ref is not None) else None
    dp_venue = (venue_now - ref.venue_ref) if (venue_now is not None and
                                               ref.venue_ref is not None) else None
    confirmed_venue = dp_venue is not None and (
        venue_polls_confirming >= 2 or (dp_book is not None and dp_book <= -0.010))
    ...
    status = "PASS"
    if dp_book is not None and dp_book <= -LEG_WARN:                 # 0.020
        out["flags"].append("SHARP_MOVED_AGAINST")
        status = "BLOCK" if dp_book <= -LEG_BLOCK_BOOK else "FLAG"   # 0.040
        absorbed = (dp_venue / dp_book) if dp_venue is not None else 0.0
        out["absorbed_share"] = absorbed
        if absorbed < STALE_ABSORB:                                  # 0.5
            out["flags"].append("STALE_VENUE_PRICE")
    if dp_venue is not None and dp_venue <= -LEG_WARN and confirmed_venue:
        out["flags"].append("VENUE_MOVED_AGAINST")
        if dp_venue <= -LEG_BLOCK_VENUE:                             # 0.050
            status = "BLOCK"
        elif status == "PASS":
            status = "FLAG"
    adj = [0.0]
    if dp_book is not None:
        adj.append(BETA_BOOK * dp_book)                              # 0.85
    if confirmed_venue:
        adj.append(BETA_VENUE * dp_venue)                            # 1.00
    p_adj = clip(ref.p_ticket + min(adj))        # most adverse confirmed move; rises are not credited
    if dp_book is None and status == "PASS":
        # A venue quote alone can raise FLAG or BLOCK; it can never earn PASS.
        status = "UNVERIFIED"
        out["flags"].append("NO_FRESH_QUOTE")
```

(`VENUE_RICH_LEVEL` and the Dabble line-gap arm are specified in §2.6 and not yet in the function.)

### 4.3 Two corrections to CLA-052

- **Window baseline.** CLA-052 §12 takes "the earliest fresh quote within W" as each book's baseline. Its store writes quotes on change only, so a line that sat still for an hour and moved two minutes ago has one tick inside the window, the move itself, and the rule sees no change. `detect_window` uses the quote in force when the window opened (the last open tick at or before `now − W`), falling back to the first tick inside the window only after a late listing or a reopen.
- **Budget scope.** CLA-052 §4 covers five sports and includes in-play ladders. §2.3 here adds MLB (the largest single line from April to September), removes in-play polling from this version, and replaces the fixed pilot figure with a cap derived from the manifest.

---

## 5. Shadow plan and promotion criteria

Everything below is pre-registered in `research/model_continuous/LOOK_LEDGER.jsonl` before the first shadow row is scored. Intervals are game-clustered; date-clustered beside them. Each sport passes or fails alone; no pooled pass-through.

| Stage | What runs | Passes when |
|---|---|---|
| **S0 Replay** | Acceptance tests 1–4; parquet replay per sport | Test 1 diff is empty; per-sport single-family move rate per 5-minute step reported; chance alarms from that rate ≤ 1 per sport-day |
| **S1 Shadow, plumbing** (14 slates, pilot profile) | Scanner writes all files; nobody reads them | Poll success ≥ 98%; credits ≤ plan + 10% and the interlock never trips with the harvester idle; ≥ 95% of watched Kalshi events mapped; `sharp_no_vig_p` present for ≥ 90% of game-line legs and ≥ 70% of prop legs at audit time; quote age at audit time ≤ 120 s for ≥ 95% of legs; book move to alert file p95 ≤ 120 s (lines) and ≤ 180 s (props); zero safety-test failures; featured cache never older than 5 minutes while present |
| **S2 FLAG evidence** | Shadow rows joined to outcomes | On legs flagged `SHARP_MOVED_AGAINST` with `p_ticket` 0.80–0.95: hit − `p_ticket` ≤ −2.0 pp with the one-sided 95% upper bound below 0; ≥ 1,600 flagged legs, ≥ 20 dates, ≥ 150 games; absolute gap between hit rate and mean `p_adj` ≤ 1.5 pp; Brier of `p_adj` below Brier of `p_ticket` on flagged legs with the date-clustered paired difference positive at 90%; unflagged legs within 1 pp of `p_ticket` |
| **S2b Stale flag** | Same rows, split by `absorbed_share` | Among flagged legs, those with `absorbed_share < 0.5` hit at least 1.5 pp below `venue_now` with the 90% upper bound below 0, ≥ 600 legs. Otherwise the stale flag is dropped and only the two move flags remain |
| **S3 Advisory in receipts** | Step 2 then step 3 of §3.3, `--enforce-audit-pass` off; receipts carry the check; builder behaviour unchanged | 14 slates with no false UNVERIFIED-as-PASS, no lookup key collision, audit run time not increased by more than 1 s per ticket, and every `sharp_disagreement_gt_7pp` block listed with its outcome (count per sport reported against §1.9) |
| **S4 BLOCK promotion** | Owner decision, per sport | BLOCK-tier legs hit ≥ 4 pp below `p_ticket` with the 90% upper bound below −1 pp on ≥ 400 legs; monotone shortfall from FLAG to BLOCK tier; paper replacements (different player, same rung class) out-hit the blocked legs by ≥ 3 pp; every Dabble slip stays at 16 legs and every replaced YES player prop is `*PROT` in 100% of paper tickets |

**Power** [C]: the design effect in §1.3 is 1.82 (clustered SE 1.70 pp against a binomial 1.26 pp on 925 legs). Detecting a 3 pp shortfall at 2.5 SE near p = 0.85 needs about 1,600 flagged band legs. The tracker yields about 715 band legs a day, 71 of them flagged, so about 23 slate days pooled; NBA alone (about 35 flagged band legs a day) needs about six to seven weeks. BLOCK-tier band legs arrive at about 8 a day, so S4 is roughly 50 slate days. NFL, NCAAF and MLB have no legs in the tracker today and cannot pass S2 until they do.

**Kill criteria:** after 30 dates, if the flagged-minus-unflagged gap has a 95% upper bound above −1 pp, retire the book-side flags and keep only the Kalshi-mid drift monitor on the existing quote log, which costs no credits. If S1 shows prop quotes refresh slower than 60 s, halve bundle A in the hot window (about 150K a month saved). If CLA-052's lead test (V2) fails, cut the 30 s tier and bursts; the gate signals do not depend on lead.

---

## 6. Limits and open items

- **The parquet store was not read and the Python was not run.** Every number here comes from JSON and JSONL through `jq`. The detector's logic has run only on four snapshots of one game. Acceptance tests 1 and 2 are the first thing to do with a normal shell.
- **No evidence at the live time scale.** The snapshot intervals are 2–6 hours, MLB is open to close, and the Kalshi panel is first to last quote. Windows of 5 and 10 minutes, feed latency and the single-family move rate are untested; the historical grid is 5 minutes at best (CLA-052 §1.4).
- **No prop steam against outcomes.** §1.6 is moneylines; §1.3 is Kalshi's own price. That a book move on a prop predicts the leg's hit rate before Kalshi reprices is assumed from those two and tested in S2.
- **§1.7 has look-ahead and an unaligned clock,** as stated there. §1.6 measures each book against the opening consensus, not its own opener, and has no sharp book.
- **Sport coverage of the leg evidence is NBA, NCAAB and NHL.** NCAAB carries the largest effect and is banned on Kalshi tickets. NHL is thin (191 flagged legs). MLB evidence is game-level only. NFL and NCAAF have none.
- **§1.3 clusters by game; NBA has 104 games.** The walk-forward test window and the full-sample by-sport table overlap in data; they are two views of one panel, not two confirmations.
- **Event counts in §2.3 are planning assumptions,** and the 3-credit featured call rests on the repo's billing note, which CLA-052's probe P1 settles for 3 credits. The governor, not the table, protects the plan.
- **Market keys marked † are unverified.** Legs in those families (team totals, blocks, completions, hockey point ladders, strikeout ladders) stay unmapped until probed.
- **The prototype omits the poller and `VENUE_RICH_LEVEL`,** and its game-line slopes are defaults.
- **The audit module is a few hours old** (landed 5:38 PM PT today per its header). Line numbers in §3.1 refer to the files as read between 18:50 and 19:06 PT, when `prebet_audit.py` had 1,567 lines, `fast_parlay_placer.py` 800 and `preplacement_gate.py` 4,060. Other agents edit these files during the day.
- **§1.9 uses the Kalshi mid in place of a sharp consensus,** and the NBA model probability appears tied to the price, so the zero NBA count is partly by construction.

## 7. Reproduction

`research/claude_architect/reports/CLA-090_scripts/README.md` holds the programs: P1 detector on the four snapshots, P2 interval denominators, P3 featured dispersion, P4 leg-panel extract, P5 move table, P6 walk-forward, P7 flagged scoring and calibration, P8 clustered errors, P9 by sport and model, P10 one-step moves and edge selection, P11 NCAAB join, P12 MLB walk-forward, P13 budget, P14 manifest arithmetic, P15 the 7 pp disagreement count. Each is a single-line `jq` program pasted inline, because the runner refuses `jq -f`; P7, P9, P10 and P15 are given by their grouping and columns rather than in full, since they reuse the loops and helpers printed for P6 and P8.
