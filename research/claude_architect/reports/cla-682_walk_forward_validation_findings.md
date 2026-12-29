# CLA-682 — Walk-Forward Validation: "Findings" (pass 2), the 2026-12-26 discovery scout

Worker 5, Claude Architect. Written Dec 28, 2026, 07:05–07:40 AM PT. Research only. I placed no bets, sent no RFQs, opened no SQLite database, edited no production file, started or stopped no daemon, and committed nothing. Every graded row used is dated Dec 26, 2026 or earlier, so the Dec 27+ holdout stays sealed. Scripts, outputs and the exact programs are in `research/claude_architect/reports/CLA-682_scripts/` (`README.md`).

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. NCAAB is measured as research; it stays off live Kalshi tickets. Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop. Nothing below proposes otherwise.

---

## 0. Bottom line

**What "Findings" means here.** The reference input is `research/discovery/2026-12-26_discovery.md`. Its `## Findings` section lists seven external results (arXiv papers, MAPIE, GitHub, a Hacker News index). Pass 1 on the "Findings" topic (CLA-177) tested a *different* "Findings" list, the GB-145 RFQ claims in `all_sport_booster_universe.md` §3. That list and its follow-ups (CLA-206, 267, 362, 456, 548, 641) are not repeated here. This pass tests the seven claims of the Dec 26 scout note against our settled legs with a chronological walk-forward. Three of them are new tests (F2, F3, F4). One (F1) extends earlier calibrator work (CLA-103, CLA-116) through the Dec 26 slate and to the placed-leg classes. One (F5) was already settled by CLA-186. Two (F6, F7) have little or nothing to test.

**Overall verdict: REJECT all seven as live changes. Nothing reaches the forward t >= 3.0 promotion bar.** The mid stays the leg probability. One method rule and one telemetry line go to shadow (§6).

| # | Finding (2026-12-26 scout) | Walk-forward result on our legs | Verdict |
|---|---|---|---|
| F1 | A prior shift to the historical base rate beats Platt and isotonic | **Mixed, and never better than the mid.** On NCAAB `cal_p` at 0.90+ the shift halves tail ECE (0.0345 → 0.0181) but cuts Brier by only 0.0007 (SE 0.0002), about 10% of the gap to the mid. Platt and isotonic beat the shift there, the opposite of the paper. Applied to the mid it makes every class worse. On placed `*PROT` YES it helps on all 4 test dates (Brier −0.0015, SE 0.0008, z 1.9), but the existing 96¢ floor already captures it. | Reject. Keep `*PROT` level as telemetry |
| F2 | Calibration error sits in thin contracts; volume weighting reverses the favourite–longshot signal | **Not replicated.** Volume is not on disk, so quote width stands in for liquidity. The mid is calibrated in every width bucket (1¢ to 5¢+, gaps within ±0.3 pp at 0.90+). Weighting by liquidity moves no band by more than 0.25 pp and flips no sign. The thin-contract error is the half-spread on the ask (−2.2 pp at 5¢+ quotes), not the mid. | Reject. Confirms "price the leg at the mid, not the ask" |
| F3 | Choose the model against an out-of-sample benchmark, not by in-sample fit | **Confirmed.** Fit-based selection picked isotonic on 99% of legs and was worse than raw in 5 of 6 class×input cells. Choosing by trailing walk-forward Brier was better than fit-based in the same 5 of 6 (e.g. YES floors −0.0012, SE 0.0006), but still no better than the plain mid anywhere. | Promote as a **method rule** for research and shadow scoring (§6.1) |
| F4 | The gap between model and market is sorting, not calibration; rescaling recovers at most about a fifth | **Confirmed, exactly.** NCAAB model Brier 0.1324 against mid 0.1215. The model's reliability term is already *smaller* than the mid's (0.0008 vs 0.0010); the whole gap is resolution (0.0064 vs 0.0174). The best rescaling (Platt) recovers 12% of the gap. | Accept as a diagnosis. No live change |
| F5 | Conformal and risk-control tooling (MAPIE) is mature | Already tested by CLA-186 on 18,208 test legs: the conformal precision gate controls a set average (wrong target for a parlay) and Venn-Abers is flat-to-worse than the mid. No new test needed. | Reject (stands) |
| F6 | Sports-betting hobby repos are low signal | No testable claim. | No action |
| F7 | Polymarket NBA favourites at 80%+ won 82% | Our 80–90¢ favourites are calibrated to the mid: NCAAB spread NO 84.6% vs 85.3% mid (n 1,011, SE 1.0 pp), spread YES 86.2% vs 84.6% (n 167), moneyline 80.7% vs 84.9% (n 83, SE 4.6 pp). No NBA/NFL/NHL/MLB moneyline sample at 80–90¢ in the tracked panel. | Consistent; no action |

**What this means for winning each leg.** Every calibrator in this note is a monotone function of one price within a class, so it cannot reorder legs inside a class. Its only possible effect is on *which legs clear a floor*. That is where the shifted versions do harm: the prior-shifted mid certifies 898 NBA YES floors at 0.90+ instead of 612, and the certified set hits 90.9% instead of 91.8%. The one place a level correction earns its keep, placed `*PROT` YES, is already handled more sharply by the 96¢ floor: 91 of 91 at 96¢+ against 84.5% at 93–96¢.

---

## 1. Relation to earlier work (what is new in pass 2)

| Earlier brief | What it did | What this pass adds |
|---|---|---|
| CLA-177 (pass 1, "Findings") | GB-145 RFQ claims: combo credit, same-game haircut, maker effects, tick grid | Nothing repeated. Different source list |
| CLA-103 | Prior shift, cell shift, Platt and isotonic on tracked legs through Dec 25; mid calibrated, NCAAB model recovers 11–15% of the gap | Dec 26 added as a test date; cells at sport×family×side (15) instead of sport; shift applied to the mid as well as the model; placed classes (`*PROT`, NO ceilings, tails) walk-forward through Dec 26; ECE added to match the paper's metric |
| CLA-116 | Rolling per-cell logit shifts and drift alerts | Not repeated; its result (shifts hurt the mid) is reproduced here with an expanding window |
| CLA-186 | Conformal gate, Venn-Abers, Kelly | Cited for F5 only |
| CLA-125, CLA-643 | Wide quotes are a trap | F2 tests the liquidity-weighting claim directly and locates the error in the ask's half-spread |
| — | — | **New:** F3 selection-procedure test, F4 Murphy decomposition, F2 width/liquidity weighting, F7 favourite band, Dabble league shift |

---

## 2. Data and method

### 2.1 Panels

| Panel | Legs | Dates | Source |
|---|---:|---|---|
| Tracked Kalshi legs with ask, mid, production `cal_p`, result | 26,977 (NBA 12,886; NCAAB 11,919; NHL 2,172) | Dec 3–26 | `CLA-186_scripts/base.jsonl` |
| Walk-forward test legs | 20,042 (NBA 10,474; NCAAB 8,178; NHL 1,390), mid 0.90+: 6,350 | 16 test dates, Dec 8–26 | `CLA-682_scripts/wf.jsonl` |
| Placed unique legs at ask 0.90+ on test dates | 3,090 (NO ceilings 1,637; YES props 592; tails 453; `*PROT` YES 380; moneylines 28) | 36 test dates, Oct–Dec 26 | `CLA-682_scripts/wf_plc.jsonl` from `CLA-175_scripts/tl.jsonl` |
| Dabble slip legs, core sports, unique | 455 test legs | 16 test dates, Oct 30–Dec 11 | `CLA-055_scripts/legs_graded.jsonl` |

Class labels on the tracked panel: **NO_CEIL** = NBA and NHL player-prop NO (ceilings); **YES_FLOOR** = NBA player-prop YES (the tracker does not mark `*PROT`; placed `*PROT` legs are scored separately in §3.2); **NCAAB_LINES** = NCAAB spread, total and moneyline (totals at 0.90+ are the extreme tail-total booster population). NFL, NCAAF and MLB have no priced tracked legs with a mid; NFL appears only in the placed panel (NO ceilings 189, `*PROT` 25, tails 10 at 0.90+). MLB has no priced settled leg on disk.

### 2.2 Walk-forward design

- **Cells.** Sport × market family × side (15 tracked cells); class × sport for placed legs.
- **Split.** Test dates start at the 6th date of the panel. Each test date's calibrator is fit on every earlier date of the same cell (expanding window, at least 200 training legs). Only prices and results from strictly earlier dates enter a fit.
- **Arms.** `raw` (the input itself), `ps` prior shift (intercept-only logistic on logit(input), fit on training legs with input 0.85+, the Zajac–Dyrek construction: move the mean to the historical base rate, no slope), `pl` Platt (intercept and slope, fit on input 0.70+), `iso` isotonic (pool-adjacent-violators on 0.5 pp bins, fit on 0.70+). Each arm is run on two inputs: the production `cal_p` (`c`) and the mid (`m`).
- **Scoring.** Brier, tail ECE over five bands (0.90–0.92, 0.92–0.94, 0.94–0.96, 0.96–0.98, 0.98+), realized hit rate of the legs each arm certifies at 0.90+, and paired Brier differences with standard errors clustered by date.
- **Information timing.** The mid and ask are the last pregame quote; `cal_p` is the production value at that quote. Results enter only as labels of earlier dates. One caveat from CLA-116: in December most grades were written in a backfill, so an expanding window on event date uses results the live system may not have had on the morning of the next slate. A one-day embargo would only shrink the training sets; it cannot rescue arms that already lose to raw.

### 2.3 Multiple-testing ledger

This pass ran 4 arms × 2 inputs × 3 tracked classes (24), 3 arms × 5 placed classes (15), 2 selection procedures × 2 inputs × 3 classes (12), 2 weightings × 4 bands (8), and 1 Dabble arm: **60 comparisons**. None is a promotion candidate. The largest favourable z against the mid anywhere is below zero (no arm beats the mid). The largest favourable z against the ask is the placed `*PROT` YES shift at 1.9, which does not survive any correction for 60 tests.

---

## 3. F1 — prior shift against Platt and isotonic

### 3.1 Tracked legs, scored on each input's own 0.90+ set

| Input | Class | n | Hit | Mean raw p | Brier raw | Brier shift | Brier Platt | Brier iso | Brier mid | Shift − raw (SE) | ECE raw → shift / Platt / iso |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| model | NCAAB lines | 3,296 | 0.9135 | 0.9480 | 0.07944 | 0.07876 | 0.07853 | **0.07846** | **0.07243** | −0.00069 (0.00020) | 0.0345 → 0.0181 / 0.0124 / 0.0062 |
| model | NO ceilings (NBA+NHL) | 2,573 | 0.9332 | 0.9356 | **0.06213** | 0.06223 | 0.06224 | 0.06266 | 0.06214 | +0.00011 (0.00008) | 0.0075 → 0.0069 / 0.0091 / 0.0130 |
| model | NBA YES floors | 658 | 0.9225 | 0.9270 | 0.07161 | 0.07201 | 0.07211 | 0.07320 | **0.07150** | +0.00041 (0.00027) | 0.0246 → 0.0213 / 0.0329 / 0.0326 |
| mid | NCAAB lines | 3,376 | 0.9440 | 0.9429 | **0.05198** | 0.05213 | 0.05215 | 0.05231 | — | +0.00015 (0.00016) | 0.0072 → 0.0029 / 0.0043 / 0.0089 |
| mid | NO ceilings | 2,362 | 0.9369 | 0.9329 | **0.05904** | 0.05910 | 0.05910 | 0.05938 | — | +0.00006 (0.00008) | 0.0096 → 0.0152 / 0.0096 / 0.0118 |
| mid | NBA YES floors | 612 | 0.9183 | 0.9246 | **0.07483** | 0.07532 | 0.07550 | 0.07616 | — | +0.00049 (0.00023) | 0.0111 → 0.0258 / 0.0268 / 0.0266 |
| mid | All | 6,350 | 0.9389 | 0.9374 | **0.05681** | 0.05696 | 0.05699 | 0.05724 | — | +0.00015 (0.00009) | 0.0040 → 0.0068 / 0.0050 / 0.0098 |

Read-across:

1. **The paper's ranking does not hold on Brier.** On the one input that is badly calibrated (NCAAB `cal_p`), isotonic and Platt beat the prior shift, not the other way round. The paper's metric, ECE, does favour the shift over raw (halved), but ECE rewards fixing the average level even when the ordering of legs stays wrong.
2. **No calibrator closes the gap to the mid.** For NCAAB, the shift recovers (0.07944 − 0.07876) / (0.07944 − 0.07243) = 9.7% of the Brier gap; Platt 13.0%; isotonic 14.0%. This matches CLA-103 (11–15%) on a longer window.
3. **Shifting the mid is harmful in every class** (+0.00006 to +0.00049 Brier). It is worst for NBA YES floors, the class with the most December drift: training on Dec 3–10, when YES props beat the mid, pushes later YES legs up just as they turned.

### 3.2 Realized hit rate of the legs each arm certifies at 0.90+

| Input | Class | raw: n / hit | shift: n / hit | Platt: n / hit | iso: n / hit |
|---|---|---|---|---|---|
| model | NCAAB lines | 3,296 / 0.9135 | 2,207 / 0.9316 | 2,270 / 0.9291 | 2,233 / 0.9279 |
| model | NO ceilings | 2,573 / 0.9332 | 2,345 / 0.9339 | 2,287 / 0.9357 | 2,431 / 0.9297 |
| model | NBA YES floors | 658 / 0.9225 | 962 / 0.9044 | 764 / 0.9110 | 965 / 0.8974 |
| mid | NCAAB lines | 3,376 / **0.9440** | 3,299 / 0.9409 | 3,298 / 0.9433 | 3,560 / 0.9360 |
| mid | NO ceilings | 2,362 / **0.9369** | 2,339 / 0.9350 | 2,245 / 0.9354 | 2,474 / 0.9293 |
| mid | NBA YES floors | 612 / **0.9183** | 898 / 0.9087 | 752 / 0.9136 | 943 / 0.8950 |

On the model, the shift raises the NCAAB certified hit rate from 91.4% to 93.2% by cutting a third of the legs, yet those legs still claim 95.5%. That is the CLA-103 trap: a level fix with a true slope below 1 leaves the survivors overconfident. On the mid, every arm lowers the certified hit rate. For YES floors, the shifted mid admits 286 extra legs and the set falls almost a point.

### 3.3 Placed legs by class (ask is the only price on placed rows)

Walk-forward per class × sport, fit on earlier dates at ask 0.85+, scored at ask 0.90+.

| Class | n | Dates | Hit | Mean ask | Mean shifted | Brier ask | Brier shift | Shift − ask (SE) | Platt − ask (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| NO ceilings (NBA 1,083, NHL 365, NFL 189) | 1,637 | 23 | 0.9334 | 0.9303 | 0.9308 | 0.06196 | 0.06228 | +0.00032 (0.00029) | +0.00011 (0.00011) |
| `*PROT` YES (NBA 355, NFL 25) | 380 | 6 | 0.8895 | 0.9352 | 0.9170 | 0.09837 | 0.09686 | **−0.00152 (0.00080)** | −0.00137 (0.00064) |
| Unprotected YES props | 592 | 27 | 0.9240 | 0.9279 | 0.9424 | 0.06993 | 0.07012 | +0.00018 (0.00031) | +0.00012 (0.00037) |
| Tail totals, spreads, team totals | 453 | 23 | 0.9161 | 0.9249 | 0.9220 | 0.07671 | 0.07687 | +0.00016 (0.00045) | +0.00024 (0.00048) |
| Moneylines | 28 | 10 | 0.9643 | 0.9257 | 0.9257 | — | — | 0 (no fit) | 0 |
| All | 3,090 | 36 | 0.9240 | 0.9296 | 0.9300 | 0.06990 | 0.06994 | +0.00004 (0.00019) | −0.00005 (0.00012) |

Tail totals by sport: NCAAB 254 legs hit 90.6% vs 92.5¢ ask; NBA 116 hit 94.8% vs 92.5¢; NHL 42 hit 92.9% vs 92.7¢; NCAAF 31 hit 83.9% vs 91.7¢; NFL 10 of 10. The shift is null for tails in every sport with a fit.

**`*PROT` YES by test date** (the only class where the shift helps):

| Date | n | Hit | Ask | Shifted | Fitted shift (logit) | Brier shift − ask |
|---|---:|---:|---:|---:|---:|---:|
| Dec 21 | 114 | 0.860 | 0.925 | 0.925 | no fit (5 training legs) | 0 |
| Dec 22 | 5 | 0.800 | 0.932 | 0.899 | −0.438 | −0.0079 |
| Dec 23 | 107 | 0.888 | 0.939 | 0.910 | −0.428 | −0.0035 |
| Dec 25 | 37 | 0.892 | 0.932 | 0.909 | −0.419 | −0.0009 |
| Dec 26 | 114 | 0.921 | 0.942 | 0.918 | −0.423 | −0.0012 |

The shift helped on all four dates where it could be fit, and the fitted value was stable at about −0.42 logit (roughly 2.5 pp at a 94¢ ask). But it is one class, five dates, z 1.9, and the ask band shows the existing rule already does the work:

| `*PROT` YES ask band | n | Dates | Hit | Mean ask |
|---|---:|---:|---:|---:|
| 0.90–0.93 | 160 | 5 | 0.8625 | 0.9106 |
| 0.93–0.96 | 129 | 6 | 0.8450 | 0.9381 |
| 0.96+ | 91 | 5 | **1.0000** | 0.9744 |

A uniform shift moves a 94¢ `*PROT` leg to about 92%; the band table says it hits about 84.5%. The 96¢ floor (CLA-276, CLA-296) is a sharper rule than any level correction, and it is already the standing research guidance.

### 3.4 Dec 26 holdout day (tracked legs, input 0.90+)

| Input | n | Hit | Raw p | Brier raw | shift | Platt | iso | mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| model | 371 | 0.9461 | 0.9341 | 0.05118 | 0.05146 | 0.05138 | 0.05211 | 0.05151 |
| mid | 334 | 0.9431 | 0.9311 | 0.05365 | 0.05361 | 0.05364 | 0.05387 | — |

Dec 26 has no NCAAB legs, so the model is the price-anchored NBA/NHL `cal_p` and sits with the mid. No calibrator moves Brier by more than 0.0003 on the day.

**F1 verdict: REJECT.** The prior shift is not better than Platt or isotonic on our legs, none of them beats the mid, and shifting the mid hurts every class. Keep the `*PROT` YES level (−0.42 logit) as a telemetry line only (§6.2).

---

## 4. F2 — thin contracts and liquidity weighting

Kalshi volume and open interest are not in any readable file (checked the tracker log, the prewarm pools and every `CLA-*_scripts` extract; the `mv`/`oi` fields there are sportsbook line moves). Quote width `w = 2 × (ask − mid)` is the liquidity proxy: a 1¢ quote is a liquid book, a 5¢+ quote a thin one.

### 4.1 Calibration at mid 0.90+ by quote width

| Width | Sport | n | Dates | Hit | Ask gap (SE) | Mid gap (SE) |
|---|---|---:|---:|---:|---|---|
| 1¢ | all | 2,738 | 21 | 0.9335 | −0.69 (0.37) | −0.19 (0.37) |
| 2¢ | all | 3,124 | 20 | 0.9401 | −0.67 (0.40) | +0.33 (0.40) |
| 3–4¢ | all | 2,404 | 21 | 0.9389 | −1.67 (0.42) | −0.01 (0.42) |
| 5¢+ | all | 282 | 18 | 0.9433 | −2.22 (1.54) | +0.29 (1.54) |
| 1¢ | NBA | 1,480 | 18 | 0.9230 | −1.17 (0.49) | −0.67 (0.49) |
| 3–4¢ | NBA | 598 | 18 | 0.9348 | −1.80 (0.98) | −0.15 (0.98) |
| 5¢+ | NBA | 57 | 11 | 0.9298 | −3.74 (2.13) | −1.19 (2.12) |
| 3–4¢ | NCAAB | 1,715 | 19 | 0.9394 | −1.77 (0.59) | −0.11 (0.59) |
| 5¢+ | NCAAB | 221 | 16 | 0.9457 | −1.92 (1.85) | +0.58 (1.85) |
| 1¢ | NHL | 198 | 15 | 0.9293 | +0.42 (1.43) | +0.92 (1.43) |

Gaps in percentage points, standard errors clustered by date. The mid is calibrated at every width. The ask's shortfall grows with width because the ask sits half a spread above the mid. "Calibration error lives in thin contracts" is true of the ask and false of the mid.

### 4.2 Count weighting against liquidity weighting (weight = 0.01 / w)

| Mid band | n | Mid gap, count-weighted | Mid gap, liquidity-weighted | Ask gap, count | Ask gap, liquidity |
|---|---:|---:|---:|---:|---:|
| 0.70–0.80 | 6,161 | +1.09 | +0.86 | +0.25 | +0.19 |
| 0.80–0.90 | 9,302 | +0.08 | −0.04 | −0.87 | −0.77 |
| 0.90–0.95 | 5,524 | −0.11 | −0.16 | −1.14 | −0.97 |
| 0.95+ | 3,024 | +0.38 | +0.32 | −0.75 | −0.58 |

No sign flips. The largest change is 0.23 pp. The paper's reversal (−12.3 pp to +6.3 pp in 0.90–0.95 favourites) came from thin Polymarket contracts that make up most of its trade count; our tracked legs are mostly 1–4¢ quotes, so count and liquidity weights agree.

**F2 verdict: REJECT** as a new effect. The useful corollary is already standing guidance: score and select at the mid, and treat a wide quote as a price problem (it costs half a spread), not a probability problem.

---

## 5. F3, F4, F5, F7 and Dabble

### 5.1 F3 — fit-based against benchmark-based selection

For each input × cell × test date, two procedures choose one arm from {raw, shift, Platt, iso}:

- **Fit-based:** the arm with the lowest in-sample Brier on that date's training legs (input 0.85+).
- **Benchmark-based:** the arm with the lowest cumulative Brier on all *earlier test dates* of the cell (input 0.85+). Before the first test date it uses raw.

| Input | Class | n | Brier raw | Fit-based | Benchmark-based | Mid | Fit − raw (SE) | Bench − raw (SE) | Bench − fit (SE) | Fit picks | Bench picks |
|---|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| model | NCAAB lines | 3,296 | 0.07944 | 0.07846 | 0.07886 | **0.07243** | −0.00098 (0.00030) | −0.00058 (0.00032) | +0.00040 (0.00025) | iso 100% | Platt 39%, iso 30%, raw 30% |
| model | NO ceilings | 2,573 | **0.06213** | 0.06262 | 0.06230 | 0.06214 | +0.00050 (0.00024) | +0.00018 (0.00010) | −0.00032 (0.00017) | iso 98% | raw 89% |
| model | NBA YES floors | 658 | 0.07161 | 0.07320 | 0.07202 | **0.07150** | +0.00160 (0.00049) | +0.00041 (0.00023) | −0.00119 (0.00055) | iso 100% | raw 75% |
| mid | NCAAB lines | 3,376 | **0.05198** | 0.05231 | 0.05228 | 0.05198 | +0.00032 (0.00016) | +0.00029 (0.00010) | −0.00003 (0.00013) | iso 100% | raw 53% |
| mid | NO ceilings | 2,362 | **0.05904** | 0.05938 | 0.05917 | 0.05904 | +0.00034 (0.00020) | +0.00013 (0.00010) | −0.00021 (0.00012) | iso 100% | raw 77% |
| mid | NBA YES floors | 612 | **0.07483** | 0.07616 | 0.07529 | 0.07483 | +0.00133 (0.00043) | +0.00045 (0.00017) | −0.00087 (0.00051) | iso 100% | raw 75% |

1. In-sample fit always prefers the most flexible arm (isotonic), which is the worst or second-worst arm out of sample in five of six cells. That is the Chen–Lim warning, on our data.
2. Benchmark-based choice beats fit-based in five of six cells and mostly falls back to raw. It loses to fit-based only on NCAAB `cal_p`, where isotonic happens to be the right repair.
3. Neither procedure beats the mid. The benchmark rule's remaining cost is the dates on which it was tricked into a calibrator by a few lucky earlier days. The fix is to include the mid itself as a candidate and require a significance margin before leaving it (§6.1).

**F3 verdict: PROMOTE as a method rule** (research and shadow scoring only; nothing in live code): choose calibrators and leg-probability sources by trailing walk-forward Brier with the mid as the default, never by in-sample fit.

### 5.2 F4 — sorting against calibration (Murphy decomposition, every test leg once, 0.02 bins)

| Class | n | Predictor | Brier | Reliability (lower is better) | Resolution (higher is better) | Uncertainty |
|---|---:|---|---:|---:|---:|---:|
| NCAAB lines | 8,178 | mid | 0.12154 | 0.00102 | **0.01743** | 0.13799 |
| | | ask | 0.12165 | 0.00093 | 0.01725 | |
| | | model `cal_p` | 0.13242 | **0.00080** | 0.00636 | |
| | | model + shift | 0.13278 | 0.00220 | 0.00748 | |
| | | model + Platt | 0.13111 | 0.00024 | 0.00708 | |
| | | model + iso | 0.13123 | 0.00037 | 0.00714 | |
| NO ceilings | 8,297 | mid | 0.12638 | 0.00084 | 0.00845 | 0.13403 |
| | | model | 0.12621 | 0.00062 | 0.00834 | |
| NBA YES floors | 3,567 | mid | 0.14577 | 0.00099 | 0.00617 | 0.15097 |
| | | model | 0.14564 | 0.00083 | 0.00606 | |

The NCAAB model is *better calibrated* than the mid across its full range. It loses by 0.0109 Brier because its resolution is a third of the market's. Rescaling cannot create resolution: the best arm (Platt) recovers 0.0013 of the 0.0109 gap, 12%. This is the arXiv 2612.19068 result on our legs ("resolution explains 79–99% of the shortfall; no monotone rescaling recovers more than about a fifth"). For NBA and NHL, production `cal_p` is price-anchored and matches the mid on both terms.

The practical consequence for the NCAAB research model is that more calibrator sweeps are wasted compute. Any NCAAB work must raise resolution, meaning new information the market lacks, and must be judged against the mid.

### 5.3 F5 — conformal and risk-control tools

CLA-186 already ran this walk-forward (18,208 test legs, Dec 10–26): a conformal precision gate at 0.90 cuts at 83¢ and certifies a set that hits 90.5%, against 94.1% for mid 0.90+. Venn-Abers on the mid scores 0.05551 against 0.05545 raw. Top-16 one-per-game selection by every conformal variant matched the mid (203 of 209). Nothing in the Dec 26 note changes those inputs. **Stands as REJECT.**

### 5.4 F7 — favourites at 80–90%

| Cell (mid 0.80–0.90) | n | Dates | Hit | Mid | Mid gap (SE) | Ask gap |
|---|---:|---:|---:|---:|---|---|
| NCAAB spread NO | 1,011 | 19 | 0.8457 | 0.8528 | −0.71 (0.95) | −1.48 |
| NCAAB spread YES | 167 | 18 | 0.8623 | 0.8461 | +1.61 (3.06) | +0.78 |
| NCAAB moneyline YES | 83 | 18 | 0.8072 | 0.8492 | −4.19 (4.59) | −4.71 |
| All tracked legs, mid 0.80–0.90 | 9,302 | 21 | 0.8530 | 0.8523 | +0.08 | −0.87 |

Consistent with the note ("heavy favourites roughly calibrated in aggregate"). The tracked panel has no NBA, NFL, NHL or MLB moneylines at 80–90¢; the placed panel has 28 moneylines at 0.90+, which hit 27 (96.4% vs 92.6¢ ask), too few to say more.

### 5.5 Dabble 16-leg slips

A per-league prior shift on the Dabble no-vig probability, fit on earlier dates (at least 40 legs), scored on 455 unique core-sport legs over 16 test dates:

| | n | Hit | Mean p | Brier |
|---|---:|---:|---:|---:|
| Raw no-vig | 455 | 0.6286 | 0.6401 | **0.22892** |
| League-shifted | 455 | 0.6286 | 0.5844 | 0.24176 |

By league: NBA 194 legs hit 59.8% vs 61.5% raw; NHL 223 hit 64.1% vs 64.7% raw, but the shift (fit on an early NHL run of misses) moved it to 53.0%; NFL 38 hit 71.1% vs 72.9%. Top 16 per slate (15 slates with 16+ legs): raw 162 hits, shifted 159. **REJECT**: the shift is worse on Brier and on slip hits. Dabble slips stay at exactly 16 legs, ranked by the sharp-anchored probability as before.

---

## 6. What goes to shadow, and the specification

Nothing goes live. Two research-side items are specified so the next workers stop re-running calibrator sweeps that cannot win.

### 6.1 Benchmark-selected probability board (implements F3)

**Purpose.** Each morning, for each cell, publish which leg-probability source is best by trailing out-of-sample evidence, defaulting to the mid. It is a research guardrail: any brief that proposes a calibrator or model must beat this board's choice forward.

**Exact definitions.**

- Cell `k` = sport | market family | side | (`PROT` flag for player YES).
- Candidates `S` = {`mid`, `ask`, `model`, `model_shift`, `model_platt`, `model_iso`, `min_model_mid`}. Calibrators are fit on dates strictly before the scoring date (expanding window, at least 200 legs, input 0.85+ for the shift, 0.70+ for Platt and isotonic).
- Trailing benchmark for candidate `s` on date `D`: `B(s, D) = Σ (p_s − y)²` over legs of cell `k` with `mid >= 0.85` on the walk-forward test dates in `[D − 14, D − 1]`, keyed on **grade timestamp**, not event date.
- Paired difference `Δ(s) = B(s) − B(mid)`, with a date-clustered SE.
- **Choice rule:** `chosen = mid` unless some `s` has `Δ(s) < 0` with `t = −Δ / SE >= 3.0` on at least 10 dates and 300 legs; then `chosen = argmin B`. Never select by in-sample fit.

**Pseudocode** (Python, not executed; the runner refused Python):

```python
def board(cell_rows, D, window=14, min_dates=10, min_legs=300, t_bar=3.0):
    tr = [r for r in cell_rows if D - window <= r.graded_date < D and r.mid >= 0.85]
    by_date = group_by(tr, key=lambda r: r.graded_date)
    best, best_t = "mid", 0.0
    for s in CANDIDATES - {"mid"}:
        diffs = [sum((r.p[s] - r.y)**2 - (r.mid - r.y)**2 for r in rows) for rows in by_date.values()]
        n = sum(len(rows) for rows in by_date.values())
        if len(diffs) < min_dates or n < min_legs:
            continue
        mean = sum(diffs) / n
        K = len(diffs)
        se = (K / (K - 1) * sum((d - mean * len(rows))**2 for d, rows in zip(diffs, by_date.values())))**0.5 / n
        t = -mean / se if se > 0 else 0.0
        if t >= t_bar and t > best_t:
            best, best_t = s, t
    return best, best_t
```

**Shadow-output schema** (one JSON line per cell per morning, `research/claude_architect/shadow/prob_board_<date>.jsonl`, research tree only):

| Field | Type | Meaning |
|---|---|---|
| `date` | string | Scoring date (PT) |
| `cell` | string | `sport|family|side|prot` |
| `chosen` | string | Selected source (`mid` by default) |
| `t_best` | number | t of the best non-mid candidate |
| `n_legs`, `n_dates` | int | Benchmark sample |
| `brier` | object | Trailing Brier per candidate |
| `delta_vs_mid` | object | `B(s) − B(mid)` per candidate, with `se` |
| `fit_pick` | string | What in-sample fit would have chosen (logged to keep showing the gap) |
| `fit_pick_fwd_cost` | number | Realised Brier of `fit_pick` minus `chosen` on the day, filled after grading |

**Backtest of this rule on the CLA-682 panel** (executed in jq on `wf.jsonl`, 14-day window keyed on event date, mid 0.85+): 1,113 cell × candidate × date windows, of which 77 met the 10-date and 300-leg minimum. **None passed t >= 3**; the best eligible window was isotonic on the NCAAB spread-NO mid at t 0.73. Without the sample minimum, a 4-date, 80-leg window (prior shift on the NCAAB spread-YES mid, Dec 13) showed t = 35.7, a pure small-sample artefact, which is why the date and leg minimums are part of the rule. So the board chooses `mid` in every cell on every date. Its value is in blocking future proposals, not in changing current legs.

### 6.2 `*PROT` YES level telemetry (from F1)

Log one line per slate: the walk-forward prior shift on placed `*PROT` YES legs at ask 0.85+ (current value −0.42 logit), the 93–96¢ band hit rate, and the 96¢+ band hit rate. Alert if the 96¢+ band misses more than its ask implies (binomial p < 0.05 over the trailing 5 dates) or if the 93–96¢ band climbs to its ask for 5 dates (which would argue for loosening the research 96¢ floor). Shadow only; the live placer is not touched.

### 6.3 Promotion criteria (for any arm in this note)

1. Beats the **mid** (not the ask, not raw model) on paired Brier with forward t >= 3.0 on at least 10 test dates, keyed on grade timestamp.
2. The legs it certifies at 0.90+ hit at least as often as mid 0.90+ legs at equal count per slate.
3. Counted in the multiple-testing ledger (this pass adds 60 comparisons) and confirmed on the untouched holdout.
4. Blaine's explicit approval before any change to live parlays, Dabble slips or live model code.

No arm here meets point 1.

---

## 7. Segment summary the brief asks for

| Segment | Legs (test, 0.90+) | Hit | Best predictor | Does any finding help? |
|---|---:|---:|---|---|
| 90%+ legs, tracked, all classes (mid 0.90+) | 6,350 | 0.9389 | mid (Brier 0.05681) | No: every arm on the mid is worse (+0.00015 to +0.00043) |
| Protected floors (`*PROT` YES, placed) | 380 | 0.8895 vs 0.9352 ask | 96¢ floor; shift second | Prior shift −0.0015 Brier (z 1.9), dominated by the 96¢ floor (91 of 91 at 96¢+) |
| Unprotected YES floors (tracked NBA) | 612 | 0.9183 | mid | No; shifting certifies 286 more legs at a lower hit rate |
| NO ceilings (tracked NBA/NHL; placed NBA/NHL/NFL) | 2,362 / 1,637 | 0.9369 / 0.9334 | mid / ask | No (all arms +0.00006 to +0.00054) |
| Extreme tail totals (tracked NCAAB totals; placed tails) | 1,377 / 453 | 0.924 / 0.916 | mid / ask | No; NCAAB model's gap is resolution (F4) |
| Right-tail breakouts | — | — | — | Not addressed by any of the seven findings |
| Dabble 16-leg | 455 | 0.6286 | raw no-vig | No: shift worse (0.2418 vs 0.2289), 159 vs 162 slip hits |
| Combo multiplier efficiency | — | — | — | Not re-tested; the note's maker-cap warning matches CLA-186 (tickets pay 48% of the ask-product multiple) and CLA-177 |
| Pre-bet and post-mortem auditing | — | — | — | F3 rule (§6.1) goes into research audits; F2 supports the existing quote-width filter |

---

## 8. Limits

1. **No Kalshi volume on disk.** F2 uses quote width as the liquidity proxy. A real volume-weighted test needs a trade-count field that no readable file has.
2. **Three sports carry the tracked panel.** NFL, NCAAF and MLB have no priced tracked legs with a mid. NFL enters only through 240 placed legs at 0.90+ (NO ceilings 189, `*PROT` 25, YES props 16, tails 10); MLB has none.
3. **Short `*PROT` history.** Placed `*PROT` YES legs exist on 6 dates; every `*PROT` statement here rests on Dec 21–26.
4. **Grade-time keying.** Training windows are keyed on event date. In live use the shadow board must key on grade timestamp (§6.1), which can only make the arms look worse.
5. **Same panels as earlier briefs.** The tracked panel is the CLA-103/CLA-186 panel. F1 numbers are therefore an extension, not an independent replication; F2, F3, F4 and the Dabble test are new analyses on it.
6. **Tooling.** Python was refused in this runner; every number comes from inline `jq` (programs in `CLA-682_scripts/README.md`). The Python in §6.1 was not executed.
