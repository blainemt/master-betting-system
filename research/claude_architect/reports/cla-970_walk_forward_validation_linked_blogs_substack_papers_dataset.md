# CLA-970 — Walk-Forward Validation: Linked blogs / Substack / papers / datasets (pass 4)

**Worker:** Claude Architect, Worker 7 (Architect/Professor). **Date:** 2026-12-30 (PT). **Status:** research only. No bets, no RFQs, no production edits, no database opened.
**Builds on:** CLA-204 (pass 1 walk-forward), CLA-294 (prototype), CLA-392 (leg rules), CLA-483 (post-mortem), CLA-575 (cross-sport), CLA-668 / 709 (live and sharp). Nothing from those reports is re-run here.
**Runner note:** Python and DuckDB are refused in this runner, so every number below comes from single-line `jq` programs over JSONL extracts. The programs are in `CLA-970_scripts/README.md`. The prototype Python in section 8 was written and not executed.

---

## 1. Executive summary

**Verdict: REJECT as leg rules. 0 promotions in about 55 cells and arms. No new shadow lead.** Two audit-protocol settings and one main-line coverage table are worth keeping as shadow telemetry (section 8); they change nothing live without Blaine's yes.

Pass 1 could read 5 linked pages. The harvester has since saved 77 more (91 on disk). I took the three claim families in the new pages that bear on a parlay leg and tested each on panels this chain had never used.

1. **"Calibration is not accuracy; a complex model only matched a trivial baseline at 76%" (blog on FiveThirtyEight's NBA model).** Confirmed on our data, and it gives a direct reading on the 75%+ main-line target. The closing favourite alone, with a strength cut learned only on earlier seasons, won **77.5% of 2,517 NFL picks** over 2005–2026 (44% of games; season-clustered t +2.6 against 75%; 2026 so far 87 of 114, 76.3%). NCAAF 68 of 84 (81.0%), NCAAB 74.4% on 95% of games and 90.1% on the half priced 75%+, NBA 73.1% walk-forward and 79.7% at a closing spread of 7+. MLB cannot reach it by selection: 0.4% of games carry a favourite at 75%+. **Main-line accuracy is set by which games are picked, not by the model.**
2. **Inside the 90c+ leg set the price sorts hits from misses only weakly, and our models sort no better.** AUC of the Kalshi mid within 90c+ legs: NBA NO ceilings 0.565, NBA YES floors 0.547, NHL NO ceilings 0.506, NCAAB tail spreads 0.687. Production `cal_p` is at or below the mid in 7 of 8 classes and the raw model in 8 of 8. Resolution is 0.2–1.6% of outcome variance in every tracker, period and MLB cell with 900 or more legs. Hit rate at 90c+ rises by moving up in price, not by re-ranking within a band.
3. **"Luck regresses: buy low, sell high" (Signal Fantasy Substack) and "a belief notebook carried across dates does not improve forecasts" (arXiv 2609.28876).** Tested as player-level carry of the residual against the market. MLB strikeout ladders, 4,075 starts: the slope of this start's surprise on the last start's is 0.003 (SE 0.018), on the last three 0.018 (SE 0.029), on all prior starts −0.052 (SE 0.046). The walk-forward offset makes Brier worse in 4 of 4 MLB cells and 4 of 4 NBA/NHL cells (NBA and NHL 90c+ ceilings t 2.1 worse). **The market has already absorbed the streak. Rejected in both directions.**
4. **"A tier is earned with closing-line value, not a good month; 300 settled bets first" (agent-scorecard page).** On 29 windows of 300 random 90c+ legs with no information: 18 of 29 show a profit at the mid (a good month is a coin flip), 4 of 29 at the screen ask, none reaches outcome t 3. The same 300 legs resolve a hit-rate gap of 5.3 pp at best, but a closing-line gain of about 0.4c. **The page is right about the metric and wrong by omission about the error bar:** closing-line moves cluster by date (design effect 36 by date against 3.3 by game), and an unclustered t flags 7 of 29 null windows at |t| ≥ 2 where the date-clustered t flags 1.
5. **Protected floors.** Nothing in the new pages speaks to them. The standing price rule holds again on this pass's unified placed-leg table: `*PROT` YES at an ask of 96c+ hit 83 of 83; under 96c, 226 of 263 (85.9% against a mean ask near 92c).
6. **Measured progress toward the targets.** Main line: 75%+ is already met by price selection alone in NFL, NCAAF, NCAAB and the top NBA band; the open job is coverage, not model accuracy. Alt lines: the 96c+ protected band is perfect on 83 legs and the 90c+ universe is calibrated to within 1 pp in all seven market-mid cells with 900 or more legs, so the remaining misses are a price-band choice and a ticket-construction problem, which is where CLA-938/942/944 are already working.

---

## 2. What earlier passes settled, and the gap this pass fills

| Pass | Result | Not covered |
|---|---|---|
| CLA-204 | 8 claims from 5 saved pages; all confirm existing policy or are rejected; rank by mid, never by model edge | 86 of 100 pages unread; the paper and every Substack post unsaved |
| CLA-294 / 392 | Claim labels are inert; ladder replay | No new claims |
| CLA-483 / 575 | Post-mortem and six-sport transfer of the same 8 claims | — |
| CLA-668 / 709 | Closing-line value is a fast audit metric, no selector (game-clustered) | Date clustering of closing-line value; a promotion threshold |

**New in this pass.**

- **New source text.** 91 pages are now saved in `research/discovery/reddit_alpha/raw/links/` against 14 on Dec 27. I listed the title of every page and read six for claims: the FiveThirtyEight NBA evaluation blog (`link_b8917fc5b514.md`), the arXiv abstract (`link_72efe1316f1a.md`), the Signal Fantasy luck-model post (`link_12b848bb54ca.md`), the agent-scorecard page (`link_4b182f7f7649.md`), the Live Bullpen Tool page (`link_f808af7bbed9.md`) and predictax (`link_4d21c20e98c7.md`). The rest are package and API pages, tools, three politics pages, a 15-minute bitcoin market tool, soccer research kits (out of scope) or pages owned by sibling briefs (umpire metric, repositories).
- **New panels for this chain.** MLB strikeout rungs with pitcher ids (25,995 rungs, 184 dates), the Kalshi period-market panel (66,975 markets), the unified 64,282-leg panel of CLA-952, the 32,100-leg tracker panel with first and last quotes, and five game tables with closing lines (NFL 24 seasons, MLB 2021–2025, NCAAB, NCAAF and NBA 2026-27).
- **New tests.** Selective main-line accuracy with as-of thresholds; Murphy decomposition and within-band AUC; player-level residual carry; a false-promotion replay of two promotion rules.

**Claims in the new pages that could not be tested.** The Live Bullpen Tool page shows a 61.1% record and +10.8% ROI on live totals in bullpen innings; no in-play MLB total prices are on disk. Predictax shows ROI tiles with no method. Three pages I tried to search (the Temple match-fixing news story, the Bloomberg feature on informed traders, and the plus-EV app post-mortem) were not read in this pass: the runner refused the search commands. CLA-668 already covered the last of these.

---

## 3. Data and method

### 3.1 Panels

| Panel | Rows | Dates | Source file | Used in |
|---|---|---|---|---|
| NFL games, closing spread and result | 7,167 regular-season games | 1999–2026 | `CLA-949_scripts/a0_nfl.jsonl` | 4.1 |
| MLB, NCAAB, NCAAF, NBA open/close game tables | 10,453 / 2,065 / 307 / 344 | 2021–Aug 2025; Nov 1–Dec 23; Oct 27–Dec 26; Oct 20–Dec 2026 | `CLA-558_scripts/oc_*.jsonl` | 4.1 |
| Kalshi tracker legs, first and last pre-tip quote, model probabilities | 32,100 | Dec 3–26 (22 dates) | `CLA-781_scripts/g781.jsonl` | 4.2, 4.4, 5.2, 6 |
| Kalshi period markets (NBA quarters and halves, NHL periods) | 66,975 | Nov 6–Dec 26 | `CLA-961_scripts/m961_per.jsonl` | 4.2 |
| Unified 80c+ leg panel (tracker, period, MLB, placed) | 64,282 | to Dec 26 | `CLA-952_scripts/u_all.jsonl` | 4.3 |
| MLB strikeout rungs, tight two-sided quotes | 25,995 rungs, 4,075 starts, 252 pitchers | Mar 25–Sep 27 2026 (184 dates) | `CLA-961_scripts/m961_mlb.jsonl` | 5.1 |

No row dated Dec 27 or later carries a result in any of these files. No SQLite database, write-ahead file or parquet was opened.

### 3.2 Definitions

- **Mid** = (bid + ask) / 2 of the leg's own side, quote width 5c or less. **Favoured side** = the side with mid 0.5+.
- **Hit minus mid** is in percentage points. **z** and **t** are date-clustered unless stated: sum of daily sums over the root of the sum of squared daily sums. NFL uses seasons as clusters.
- **Walk-forward** means every threshold or slope used on date *d* was computed from rows dated before *d*.
- **Start surprise** (MLB) = sum over the quoted rungs of (result − mid). It is strikeouts minus the market's expectation, censored at the ends of the quoted ladder.
- **Carry feature** = mean surprise over prior starts (MLB), or mean signed residual over the player's legs on prior dates, YES legs counted +, NO legs − (NBA, NHL; at least 5 prior legs).
- **Closing-line value** = last pre-tip mid minus entry price. Entry is the first logged ask (ask basis) or the first logged mid (mid basis).

### 3.3 Red-team checks (Maya's role)

1. **Leak check.** MLB carry features use `select(.d < current date)`; the first start of every pitcher has a null feature. Tracker carry uses prior dates only, so same-night ladder legs never feed each other.
2. **Through-the-origin slope.** The start-level slopes omit an intercept. The mean surprise is +0.02 and the mean feature +0.05 to +0.08, so the omitted term moves the slope by under 0.001.
3. **Centring.** My first design-effect pass used uncentred sums and returned 385 for closing-line value by date. The centred figure is 35.8. Only centred figures are reported.
4. **Threshold choice.** The MLB hot/cold cut (±1.0 strikeout per start over three starts) and the tracker cut (±0.05) were fixed before any outcome table was printed. Nothing was re-cut.
5. **Post hoc cells.** Two cells stood out and neither becomes a lead: see 5.1.
6. **In-sample bands are labelled.** Band tables in 4.1 are descriptive; only the rows marked walk-forward used as-of thresholds.
7. **Multiple testing.** About 55 cells and arms were scored. One z beyond ±2.5 is expected by chance about once; two were seen (5.1).

---

## 4. Test A — "calibration is not accuracy"

**The claim.** The blog argues that FiveThirtyEight judged its NBA model by calibration, that a model can be perfectly calibrated and useless, and that on 75 playoff series the model and a seed-only baseline each got 57 right (76%). The arXiv abstract adds that all 12 language models trailed the market's own forecasts.

### 4.1 Main-line accuracy of the closing favourite, with as-of selection

For each sport the pick rule is "take the favourite when its closing strength is at or above a cut". The cut for a date (NFL: a season) is the smallest grid value at which favourites on earlier dates won 75%+ (100 prior picks minimum).

| Sport | Games in test span | Cut learned (first → last) | Picks | Coverage | Wins | Accuracy | t against 75% |
|---|---|---|---|---|---|---|---|
| NFL 2005–2026 | 5,676 | spread 7 → 4.5 | 2,517 | 44.3% | 1,951 | **77.5%** | +2.6 (22 seasons) |
| NFL 2021–2026 only | 1,589 | 4.5 | 758 | 47.7% | 570.5 | 75.3% | — |
| NCAAF 2026 | 102 | 0.59 → 0.57 | 84 | 82.4% | 68 | **81.0%** | +1.7 |
| NCAAB 2026-27 | 1,956 | 0.50 → 0.53 | 1,854 | 94.8% | 1,379 | 74.4% | −0.5 |
| NBA 2026-27 | 205 | spread 3 → 5 | 134 | 65.4% | 98 | 73.1% | −0.4 |
| MLB 2021–Aug 2025 | 415 after the cut first qualifies | 0.72 | 5 | 1.2% | 1 | — | — |

Ties count half in NFL. NHL has 139 games on file (favourite 66.2%), too few for a walk-forward cut.

Descriptive bands (in sample, for sizing the coverage question):

| Sport | Band | Games | Favourite won | Mean closing probability |
|---|---|---|---|---|
| NFL 1999–2026 | spread under 3 / 3–4 / 4.5–6.5 / 7–9.5 / 10–13.5 / 14+ | 1,439 / 2,163 / 1,409 / 1,265 / 678 / 213 | 53.3 / 61.1 / 68.8 / 75.9 / 83.0 / 91.5% | — |
| NBA 2026-27 | spread under 3 / 3–4.5 / 5–6.5 / 7–9.5 / 10+ | 86 / 74 / 51 / 75 / 58 | 53.5 / 66.2 / 66.7 / 70.7 / 91.4% | — |
| NCAAB (DraftKings close) | 0.50–0.60 / 0.60–0.70 / 0.70–0.75 / 0.75–0.85 / 0.85–0.90 / 0.90–0.96 / 0.96+ | 481 / 384 / 167 / 277 / 149 / 224 / 380 | 48.9 / 61.2 / 70.1 / 77.6 / 85.2 / 93.3 / 99.2% | 54.7 / 64.8 / 72.5 / 79.8 / 87.6 / 93.1 / 98.3% |
| MLB | favourite 0.70+ / 0.75+ | 429 / 43 | 71.6 / 74.4% | 72.2 / 76.4% |

Overall favourite accuracy with no selection: MLB 58.0%, NHL 66.2%, NFL 66.6%, NBA 68.3%, NCAAF 72.3%, NCAAB 73.5%.

**Reading.** A 75%+ main-line record is reachable today from the closing price alone in four of six sports, at a coverage of 44% (NFL), about 39% (NBA at spread 7+, 106 of 133), 50% (NCAAB at 0.75+, 928 of 1,030 = 90.1%) and 82% (NCAAF). In MLB and NHL the game mix does not contain enough 75% favourites, so a main-line target there has to be defined on a subset or on a different market. This is the blog's finding on our own games: the complex model and the trivial baseline tie because the matchup mix sets the number.

### 4.2 The same reading on Kalshi mids

| Market | Favourites | Hit | Mean mid | Share at 0.75+ | Hit at 0.75+ |
|---|---|---|---|---|---|
| NCAAB game moneyline (tracker, Dec 3–26, one favourite per game) | 428 | — | — | 270 (63%) | **91.5%** (mid 90.0%) |
| NBA period winner (quarters and halves) | 1,829 | 52.5% | 53.3% | 19 (1.0%) | 16 of 19 |
| NHL period winner (three-way) | 1,050 | 41.0% | 39.8% | 0 | — |

NCAAB moneyline by mid band: 0.50–0.65 hit 54.4% (mid 58.8%, 68 games); 0.65–0.75 68.0% (70.2%, 75); 0.75–0.85 82.9% (80.2%, 82); 0.85–0.90 87.8% (87.6%, 41); 0.90–0.96 92.7% (93.2%, 55); 0.96+ **92 of 92** (97.8%).

Period winners are coin flips by construction. They are not anchor material; a "winning-side YES" anchor has to be a full-game line.

### 4.3 Murphy decomposition of 90c+ legs (Brier = reliability − resolution + uncertainty)

2c bins. Reliability is the calibration error; resolution is how much the price separates hits from misses inside the set.

| Panel / leg type | Legs | Hit | Mid | Reliability ×10⁻⁴ | Resolution ×10⁻⁴ | Resolution as % of uncertainty |
|---|---|---|---|---|---|---|
| Tracker NO ceilings (NBA, NHL) | 3,247 | 93.7% | 93.2% | 1.5 | 1.6 | 0.3% |
| Tracker YES floors (standard series) | 914 | 92.2% | 92.5% | 0.6 | 4.3 | 0.6% |
| Tracker tail lines (NCAAB) | 5,375 | 94.5% | 94.3% | 0.5 | 8.5 | 1.6% |
| Tracker NCAAB moneyline | 147 | 97.3% | 96.1% | 17.1 | 29.1 | 11.0% |
| Period tail lines | 10,949 | 92.1% | 92.6% | 0.3 | 2.5 | 0.3% |
| Period winners | 1,596 | 95.1% | 95.6% | 0.8 | 1.6 | 0.4% |
| MLB strikeout floors | 1,543 | 93.0% | 92.1% | 1.9 | 1.2 | 0.2% |
| MLB strikeout NO ceilings | 4,502 | 92.6% | 93.5% | 1.4 | 5.4 | 0.8% |
| Placed NO ceilings (score = ask) | 1,068 | 93.4% | 92.3% | 2.1 | 1.8 | 0.3% |
| Placed standard YES floors (ask) | 405 | 89.4% | 92.1% | 13.1 | 4.4 | 0.5% |
| **Placed `*PROT` YES floors (ask)** | 346 | 89.3% | 93.5% | 44.8 | 46.1 | 4.8% |
| Placed tail lines (ask) | 216 | 94.0% | 95.0% | 5.8 | 21.3 | 3.8% |

Bucket detail for the two rows that matter most:

| `*PROT` YES ask band | Legs | Hit | | MLB NO ceiling mid band | Legs | Hit |
|---|---|---|---|---|---|---|
| 90–92c | 90 | 88.9% | | 90–92c | 1,111 | 88.8% |
| 92–94c | 102 | 81.4% | | 92–94c | 1,266 | 93.0% |
| 94–96c | 71 | 88.7% | | 94–96c | 1,523 | 93.9% |
| 96–98c | 37 | 100% | | 96–98c | 581 | 95.7% |
| 98c+ | 46 | 100% | | 98c+ | 21 | 95.2% |

The period-winner row is mostly the NO side of one outcome in a two- or three-way period market. The placed rows are scored at the ask because no mid is on file for them.

**Reading.** Every market-mid cell with 900 or more legs is calibrated (reliability under 2 × 10⁻⁴, hit within 1 pp of the mid) and almost flat inside the band. The 147-leg NCAAB moneyline cell has 4 misses and is too small to read. The one large resolution figure belongs to protected floors, and it is the 96c step: 83 of 83 at 96c+, 226 of 263 below. That step is price, already in the standing rule.

### 4.4 Does any score sort winners inside the 90c+ set? (AUC, tracker, Dec 3–26)

| Class | Legs | Misses | Mid | Ask | `cal_p` | Raw model | Dates where mid beat `cal_p` |
|---|---|---|---|---|---|---|---|
| NBA NO ceiling | 2,711 | 167 | 0.565 | 0.561 | 0.564 | 0.541 | 8 of 16 |
| NBA YES floor | 914 | 71 | 0.547 | 0.548 | 0.541 | 0.517 | 7 of 12 |
| NHL NO ceiling | 536 | 36 | 0.506 | 0.524 | 0.517 | 0.478 | 3 of 6 |
| NCAAB spread NO | 2,719 | 124 | 0.687 | 0.690 | 0.560 | 0.589 | 11 of 14 |
| NCAAB spread YES | 363 | 10 | 0.762 | 0.779 | 0.660 | 0.675 | 2 of 2 |
| NCAAB total NO | 1,093 | 74 | 0.580 | 0.579 | 0.556 | 0.576 | 7 of 13 |
| NCAAB total YES | 1,200 | 90 | 0.611 | 0.614 | 0.580 | 0.591 | 7 of 9 |
| NCAAB moneyline | 147 | 4 | 0.850 | 0.852 | 0.602 | 0.614 | — |

Per-date comparisons use dates with at least 3 hits and 3 misses. The mean per-date AUC gap, mid minus `cal_p`, is +0.005 (SE 0.010) on NBA ceilings and +0.074 (SE 0.046) on NCAAB tail spreads.

**Reading.** On NBA and NHL props at 90c+ the mid is barely better than a coin at telling which legs will miss (0.51–0.57). The model adds nothing to that, and in NCAAB it subtracts. So the 16-leg and ladder problem is not "find the safest 90c legs by a better score". It is "buy a higher band where it exists, and stop paying for sorting that nobody can show". That agrees with CLA-204 (rank by mid) and sharpens it: ranking by mid inside a band is worth little too; the band is the decision.

---

## 5. Test B — luck regression and the belief notebook

**The claims.** The Substack post reports 94.1% and 94.3% accuracy on strong sell and buy calls for hitters (94.6% and 82.1% for pitchers) from seven layers of luck signals, against about 70% for plain regression to the mean. The arXiv abstract reports that carrying a belief notebook across dates does not consistently improve forecast quality. For a leg the question is the same in both: once the market has priced a player, does his recent run against that price say anything about tonight?

### 5.1 MLB strikeout ladders (new sport for this chain; 184 dates)

Start level, 4,075 starts, surprise SD 1.87 strikeouts:

| Carry feature | Starts | Slope of this start's surprise on the feature | SE (date-clustered) |
|---|---|---|---|
| Last start's surprise | 3,823 | +0.003 | 0.018 |
| Mean of last 3 starts | 3,356 | +0.018 | 0.029 |
| Mean of all prior starts | 3,823 | −0.052 | 0.046 |

Regression to the mean would show as a negative slope, momentum as a positive one. All three are zero. Two sibling briefs filed today reached the same place by other routes, going by their index notes (I did not read the reports): CLA-966 reports a lag-1 correlation of 0.010 for MLB pitcher form against the mid, and CLA-963 reports NBA streak content null against the mid. The three results share the MLB rung panel and the tracker, so they are one finding seen three ways, not three confirmations.

Legs at a mid of 90c+ by luck class (HOT = last-3 mean surprise of +1.0 or more; COLD = −1.0 or less; NA = fewer than 3 prior starts):

| Leg | Class | Legs | Starts | Hit | Mid | Ask | Hit − mid | z |
|---|---|---|---|---|---|---|---|---|
| YES floor | HOT | 316 | 309 | 93.0% | 92.3% | 93.4% | +0.7 | 0.5 |
| YES floor | MID | 852 | 848 | 92.4% | 92.1% | 93.2% | +0.3 | 0.4 |
| YES floor | COLD | 219 | 219 | 93.2% | 92.1% | 93.3% | +1.0 | 0.6 |
| YES floor | NA | 156 | 155 | 96.2% | 92.1% | 93.5% | +4.1 | 2.4 |
| NO ceiling | HOT | 769 | 586 | 93.9% | 93.4% | 94.3% | +0.5 | 0.5 |
| NO ceiling | MID | 2,451 | 1,919 | 91.8% | 93.5% | 94.5% | −1.7 | −2.8 |
| NO ceiling | COLD | 636 | 497 | 93.2% | 93.4% | 94.3% | −0.2 | −0.2 |
| NO ceiling | NA | 646 | 498 | 93.7% | 93.7% | 95.0% | −0.1 | −0.1 |

Walk-forward offset (probability = mid + b × signed feature, b from earlier dates only; final b 0.0001 per strikeout):

| Cell | Legs | Dates | Brier, offset minus mid | t |
|---|---|---|---|---|
| All favoured legs 80c+ | 10,897 | 167 | +0.00012 | 1.5 (worse) |
| Floors 90c+ | 1,387 | 161 | +0.00013 | 1.1 (worse) |
| NO ceilings 90c+ | 3,856 | 167 | +0.00011 | 1.3 (worse) |
| All 90c+ | 5,243 | 167 | +0.00011 | 1.5 (worse) |

**The two cells that stand out are not luck effects.**

- *Floor / NA (+4.1 pp, z 2.4).* 99 of the 156 legs are 2+ strikeout floors, which hit 98.0% against a 92.2% mid; the 3+ floors in the same cell hit 90.9% (44 legs). This is CLA-931's shadow lead S931-1 (2+ floors) seen through a different filter, not a new-pitcher effect. No new lead is opened.
- *Ceiling / MID (−1.7 pp, z −2.8).* The shortfall of MLB NO ceilings is already on file (S961-1). It sits in the middle class and is absent in both the hot and the cold class, so it is not monotone in luck and cannot be read as "sell high". It stays a veto-direction shadow, unchanged.

### 5.2 NBA and NHL tracker props (12,619 legs with 5+ prior legs for the player; 477 players; 17 test dates)

Legs at 90c+. WITH = the leg agrees with the player's recent run against the market (signed feature +0.05 or more); AGAINST = it bets on a reversal.

| Class | Run | Legs | Hit | Mid | Hit − mid | z |
|---|---|---|---|---|---|---|
| NBA NO ceiling | AGAINST (player ran hot) | 733 | 95.4% | 93.5% | +1.8 | 1.9 |
| NBA NO ceiling | FLAT | 805 | 93.8% | 93.4% | +0.4 | 0.6 |
| NBA NO ceiling | WITH (player ran cold) | 685 | 92.8% | 93.3% | −0.5 | −0.6 |
| NBA YES floor | AGAINST (player ran cold) | 217 | 90.3% | 92.6% | −2.3 | −1.4 |
| NBA YES floor | FLAT | 321 | 91.3% | 92.5% | −1.2 | −0.9 |
| NBA YES floor | WITH (player ran hot) | 257 | 92.6% | 92.3% | +0.4 | 0.2 |
| NHL NO ceiling | AGAINST / FLAT / WITH | 45 / 24 / 55 | 97.8 / 95.8 / 96.4% | 92.8 / 92.4 / 92.6% | +5.0 / +3.4 / +3.8 | 1.8 / 0.8 / 1.9 |

The NBA ceiling row says "hot players come back down" (regression). The NBA floor row says "cold players stay cold" (momentum). The two readings contradict each other, neither reaches z 2, and the NHL cells are the same in every class. Walk-forward: Brier worse in all four cells (all legs +0.00015, t 0.7; 90c+ +0.00027, t 1.9; 90c+ floors +0.00017, t 0.5; 90c+ ceilings +0.00030, t 2.1).

**Verdict for Test B: rejected in both directions, three sports.** Together with CLA-204 claim 8 (raw last-5 and last-20 records) and CLA-956 (rate carry), the streak family is closed for this chain: `hypothesis_families.jsonl` should carry it as dead.

---

## 6. Test C — how a rule earns promotion

**The claims.** The agent-scorecard page sets a ladder: paper only, then a live test once 300 bets have settled, then small capped stakes, then full policy; "the full tier is earned with closing-line value, not with a good month"; and "the referee scores every candidate, not only the bets".

### 6.1 Replay on strategies with no information

9,310 tracker legs with a first-screen ask of 90c+ and width 5c or less (Dec 3–26, 868 games, 21 dates) were dealt into 10 strategies by a hash of the ticker, then cut into consecutive windows of 300 bets (29 windows, about 7 dates each).

| Rule applied to a 300-bet window | Null windows passing | Rate |
|---|---|---|
| Profit at the mid ("a good month" at a fair price) | 18 of 29 | 62% |
| Profit at the screen ask | 4 of 29 | 14% |
| Closing-line value positive, ask basis | 0 of 29 | 0% |
| Closing-line value positive, mid basis | 17 of 29 | 59% |
| Mid-basis closing-line value, unclustered \|t\| ≥ 2 | 7 of 29 | 24% |
| Mid-basis closing-line value, date-clustered \|t\| ≥ 2 | 1 of 29 | 3% |
| Outcome t ≥ 3 (our standing rule), ask or mid basis | 0 of 29 | 0% |
| Any closing-line t ≥ 3, either clustering | 0 of 29 | 0% |

### 6.2 Why: variance and clustering of the two metrics

| Per-leg quantity | Mean | SD | Design effect by game | Design effect by date |
|---|---|---|---|---|
| Result − first ask | −0.95 pp | 0.251 | 1.49 | 0.91 |
| Last mid − first ask | −1.22c | 1.05c | 3.29 | 35.8 |
| Last mid − first mid | +0.02c | 0.87c | — | — |

Outcomes are nearly independent across a slate. Price moves are not: a slate drifts together. A date design effect of 35.8 on about 443 legs per date is an intraclass correlation near 0.08.

### 6.3 Settled legs needed for t = 3

n = 9 × variance × design effect / gap². Outcome variance 0.0629 (measured, 90c+ entry), game design effect 1.49. Closing-line: SD 1.05c, about 41 legs per date in a window, design effect 1 + 40 × 0.079 = 4.2, so the closing-line column is approximate. The 96c+ figure assumes a 98% hit rate.

| True gap | Legs needed on outcomes | Legs needed on closing-line value |
|---|---|---|
| 1 pp / 1c | 8,435 | about 40 |
| 2 pp / 0.5c | 2,109 | about 170 |
| 3 pp | 937 | — |
| 5 pp | 337 | — |
| Smallest gap 300 legs can show | 5.3 pp (3.0 pp for 96c+ floors) | about 0.4c |

**Reading.**

- "Not a good month" is correct and measurable: at a fair price a no-information rule shows a winning 300-bet window 62% of the time.
- 300 settled bets is a sensible gate for a claim about **price** (beating the close). It is far too few for a claim about **hit rate against the close**, which is what every shadow lead in this family is (S931-1, S961-1, S962-1 and the rest all say the closing mid itself is off). A 2 pp lead needs about 2,100 settled legs; that is the number to put next to each lead.
- Closing-line t-statistics must be clustered by date. CLA-668's "78 times fewer legs" was game-clustered and stands as an order of magnitude; the correct clustering unit for a go/no-go is the slate.
- "Score every candidate, not only the bets" is already how CLA-945 and CLA-950 found that gates validated on placed legs fail on the unselected universe. Keep it as a required column in every lead's ledger row.

---

## 7. What this means for each leg type

| Priority | Finding in this pass | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | 83 of 83 at 96c+; 226 of 263 below. No carry or luck signal improves them. No linked page addresses them | Keep the 96c rule. No change |
| Right-tail breakouts | Hot streak against the market does not predict a breakout (MLB slope +0.02 ± 0.03; NBA floors WITH +0.4 pp) | No rule |
| NO ceilings | NBA ceilings calibrated (93.7% vs 93.2% mid); no "sell high" effect that survives walk-forward. MLB shortfall unchanged and not luck-driven | Keep S961-1 as a veto-direction shadow for the 2027 season |
| Independent tail-total and spread boosters | NCAAB tail lines are the one class where price sorts well inside the band (AUC 0.69, resolution 1.6%) | Within a booster class, the higher-priced rung is the measurably safer one. Standing rung rules unchanged |
| Winning-side anchors | 75%+ is available from price alone on NFL spread 4.5+ (77.5% walk-forward), NCAAB 0.75+ (90.1%; Kalshi mids 91.5%), NBA spread 7+ (79.7%, in sample). Period winners are coin flips | Anchor only on full-game lines; treat MLB and NHL sides as not anchor-grade |
| Dabble 16-leg accuracy | Within-band AUC 0.51–0.57 on NBA and NHL props means re-ranking 90c+ legs cannot lift a 16-leg slip much; band choice does | Keep ranking by mid; fill from the highest band first. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | No new evidence. A good 300-ticket month says nothing (6.1) | Judge multiplier experiments on fill price per unit of leg product, date-clustered |
| Pre-bet and post-mortem audit | Promotion replay in section 6 | Add the two audit settings in 8.4 (shadow) |

If a safer ceiling rung is at its exposure cap, the standing rule applies unchanged: switch to a different player. Nothing here supports dropping to a tighter rung. Every Kalshi parlay keeps Protected Picks on and every YES player prop stays `*PROT`.

---

## 8. Implementable spec (shadow only)

### 8.1 Feature definitions

| Field | Definition | Available |
|---|---|---|
| `fav_strength` | NFL, NBA: absolute closing spread. Other sports: favourite's no-vig closing probability, or the Kalshi mid of the favourite | pre-game |
| `ml_cut_asof` | Smallest grid cut at which favourites on earlier dates won 75%+, minimum 100 prior picks. Grid: spread 0 to 12 by 0.5; probability 0.50 to 0.90 by 0.01 | pre-game |
| `ml_grade` | `A75` if `fav_strength` ≥ `ml_cut_asof`, `B` otherwise, `NA` when no cut qualifies (MLB, NHL today) | pre-game |
| `band` | 2c band of the leg's own mid | pre-game |
| `carry_z` | Signed prior residual of the player (section 3.2). **Telemetry only; closed as a selector** | pre-game |
| `clv_mid` | Last pre-tip mid minus entry mid | at tip |
| `t_clv_date` | Date-clustered t of `clv_mid` over a rule's settled legs | after each slate |
| `t_out_date` | Date-clustered t of (result − closing mid) | after grading |
| `n_needed` | 9 × 0.0629 × 1.49 / gap² for the lead's claimed gap | fixed per lead |

### 8.2 Thresholds

| Setting | Value | Basis |
|---|---|---|
| Main-line grade A75 cut today | NFL spread 4.5; NBA spread 5 (walk-forward) or 7 (conservative); NCAAB 0.53 for 74%, 0.75 for 90%; NCAAF 0.57 | 4.1 |
| Minimum settled legs before a hit-rate lead is scored at all | 300, and never promoted on it | 6.3 |
| Promotion of a hit-rate lead | forward date-clustered t ≥ 3.0 on outcomes (standing rule) **and** settled legs ≥ `n_needed` | 6.3 |
| Promotion of a price or timing rule | date-clustered `t_clv_date` ≥ 3.0 over 300+ legs on 10+ dates | 6.1, 6.2 |
| Streak or luck fields | no threshold; not used | 5 |

### 8.3 Prototype (not executed in this runner)

```python
import math
from collections import defaultdict

def asof_cut(history, grid, target=0.75, min_picks=100):
    """history: list of (strength, won) from dates strictly before today."""
    for c in grid:                                   # grid ascending
        picks = [w for s, w in history if s >= c]
        if len(picks) >= min_picks and sum(picks) / len(picks) >= target:
            return c
    return None

def ml_grade(strength, cut):
    if cut is None:
        return "NA"
    return "A75" if strength >= cut else "B"

def clustered_t(rows, value, key):
    """rows: dicts; value(row) -> float; key(row) -> cluster id (slate date)."""
    sums = defaultdict(float)
    for r in rows:
        sums[key(r)] += value(r)
    ss = sum(v * v for v in sums.values())
    return sum(sums.values()) / math.sqrt(ss) if ss > 0 else 0.0

def n_needed(gap, var=0.0629, deff=1.49, t=3.0):
    return math.ceil(t * t * var * deff / (gap * gap))

def lead_status(rows, claimed_gap):
    """rows: settled legs of one shadow lead, each with y, close_mid, date."""
    n = len(rows)
    t_out = clustered_t(rows, lambda r: r["y"] - r["close_mid"], lambda r: r["date"])
    need = n_needed(claimed_gap)
    if n < 300:
        return "TOO_EARLY", t_out, need
    if abs(t_out) >= 3.0 and n >= need:
        return "ELIGIBLE_FOR_BLAINE_REVIEW", t_out, need
    return "SHADOW", t_out, need

def price_rule_status(rows):
    """rows: settled legs of a price/timing rule with entry_mid, close_mid, date."""
    dates = {r["date"] for r in rows}
    t_clv = clustered_t(rows, lambda r: r["close_mid"] - r["entry_mid"], lambda r: r["date"])
    if len(rows) >= 300 and len(dates) >= 10 and t_clv >= 3.0:
        return "ELIGIBLE_FOR_BLAINE_REVIEW", t_clv
    return "SHADOW", t_clv
```

### 8.4 Shadow output schema (one JSON line per leg or game)

```json
{"schema": "cla970.v1", "ts_pt": "2026-12-30T07:55:00", "slate": "2026-12-30",
 "kind": "game|leg", "sport": "nfl", "event": "…", "ticker": "…", "side": "yes",
 "is_prot": false, "mid": 0.94, "ask": 0.95, "band": "94-96",
 "fav_strength": 6.5, "ml_cut_asof": 4.5, "ml_grade": "A75",
 "carry_z": 0.03, "entry_mid": 0.94, "close_mid": null, "clv_mid": null,
 "lead_id": null, "lead_claimed_gap": null, "lead_n": null, "lead_n_needed": null,
 "t_out_date": null, "t_clv_date": null, "status": "SHADOW",
 "result": null, "candidate_not_bet": true}
```

`candidate_not_bet` is true for every scored leg that was not placed, so the ledger scores the whole candidate set. `is_prot` must be parsed from the series segment (`split("-")[0] | endswith("PROT")`), not from the full ticker.

### 8.5 Promotion criteria

1. Nothing in this report goes into live parlays, Dabble slips or live model code. The verdict is reject; the settings above are shadow telemetry.
2. A hit-rate lead needs forward date-clustered t ≥ 3.0 on outcomes, at least `n_needed` settled legs, one untouched holdout and an entry in the multiple-testing ledger for every version tried. Then Blaine sees it.
3. A price or timing rule may be judged on closing-line value, date-clustered, 300+ legs over 10+ slates. Then Blaine sees it.
4. A good month, a profit at the mid, or an unclustered closing-line t is never evidence.
5. Main-line grade `A75` is a coverage label for choosing anchors, not a probability. The leg probability stays the tight mid.

---

## 9. Sealed forward tests (registered now; results for Dec 27 onward not opened)

| Id | Statement | Pass condition |
|---|---|---|
| T970-1 | NFL favourites at a closing spread of 4.5+ in weeks dated Dec 27 2026 onward win 75%+ | At least 75% once 40 picks have settled; report the count either way |
| T970-2 | NBA favourites at a closing spread of 7+ from Dec 27 win 75%+; at 5–6.5 they do not | 7+ at 75%+ and the 5–6.5 band under 72%, at 60 picks each |
| T970-3 | Player carry stays null: NBA 90c+ NO ceilings on players running hot hit within ±1.5 pp of the mid | Gap inside ±1.5 pp at 500 legs; outside it, reopen 5.2 |
| T970-4 | Date-clustered mid-basis closing-line t of all placed pre-game legs, Dec 27–31, is inside ±2 | Outside ±2 means entry timing is moving price and goes to the CLA-953 lane |
| T970-5 | `*PROT` YES at 96c+ keep hitting at or above their ask; under 96c stay below it | Same statement as the sealed tests of CLA-937 and CLA-961; scored there |

The registration is also in `CLA-970_scripts/sealed_forecast_dec27_on.json`.

---

## 10. Limits

- **Sample sizes at the season level.** NBA (344 games), NCAAF (307) and NHL (139) are one partial season. The NBA walk-forward figure (73.1%) and the 7+ band (79.7%) differ by more than their standard errors allow me to separate.
- **NCAAB small favourites.** DraftKings favourites at 0.50–0.60 won 48.9% against 54.7% claimed (481 games, about z −2.5). I did not chase it: it is a book-price de-vig question, pass 1 saw the mirror image at the top end, and Kalshi mids in the same band are 5 pp off on only 68 games.
- **Hash strategies are not real strategies.** They show what no information looks like. A rule with real selection can have a different variance; the design effects in 6.2 are the part that transfers.
- **Tracker cadence.** First-to-last quote moves are small (SD about 1c) partly because the tracker logs a leg a few times a day. A finer tape would raise the closing-line SD and the legs needed.
- **Censoring.** MLB surprise is censored at the quoted ladder ends, which shrinks extreme starts. That biases the carry slope toward zero slightly; the leg-level tables do not depend on it.
- **Pages not read.** Three of the new pages (section 2) and 80-odd tool, package and off-topic pages. Web access is withheld in this runner by design, so no page was fetched.
- **Reference files.** No production file was read for line numbers in this pass.

---

## 11. Files

| File | Content |
|---|---|
| `CLA-970_scripts/README.md` | Every `jq` program used, with golden values |
| `CLA-970_scripts/s1_mlb_starts.jsonl` | 4,075 pitcher starts: quoted rungs, start surprise, as-of carry features |
| `CLA-970_scripts/multiple_testing_ledger.jsonl` | One row per test family with cells scored and outcome |
| `CLA-970_scripts/sealed_forecast_dec27_on.json` | Registration of T970-1 to T970-5 |
