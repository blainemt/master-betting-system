# CLA-201: Walk-Forward Validation: Harvest coverage

**Author:** Claude Architect (Worker 5) · **Date:** 2026-12-27 · **Status:** research / spec / prototype only. No bets, RFQs, production edits, database access, commits or web requests. $0 at risk.

## Verdict

**Reject "harvest coverage" as a leg feature. Keep it as a research-planning audit, and fix three harvest defects it exposes.**

1. "Harvest coverage" is not a hypothesis. It is the heading of a status table in `research/discovery/reddit_alpha/catalog.md:98-501`: one row per subreddit with thread count, threads scoring 12 or more, and threads whose comments were captured. The brief generator turned the heading into a validation topic.
2. I tested the only predictive reading the table supports: that legs in sports and markets with little public-analytics coverage are priced or modelled worse, so a coverage tier should correct their probability. It does not.

| Panel (90%+ legs, walk-forward) | Test legs · dates | Brier, baseline | Brier, with coverage tier | Difference (date-clustered SE) |
|---|---|---|---|---|
| Tracked Kalshi legs, market mid | 6,131 · 15 | 0.05653 | 0.05655 | +0.00002 (0.00002), worse |
| Placed Kalshi legs, ask | 2,773 · 30 | 0.07109 | 0.07137 | +0.00029 (0.00021), worse |
| Tail-total tables, six sports | 136,999 · 2,449 clusters | 0.05110 | 0.05111 | +0.00002 (0.00001), worse |
| Tracked legs, production `cal_p` | 6,258 · 15 | 0.07277 | 0.07241 | −0.00036 (0.00012), better, but still +0.00344 (0.00081) behind the mid |
| Dec 26 holdout, market mid | 330 · 1 | 0.05166 | 0.05164 | −0.00002 (0.00002), nil |

3. The single gain (on `cal_p`) is the known NCAAB over-confidence of the model, re-found under another name. It recovers 9.5% of the gap to the mid; `min(cal_p, mid)` recovers 95%.
4. Coverage cannot be separated from sport. With six sports the tier is a coarser copy of a per-sport offset, and the per-sport offset scores within 0.00003 of it in every panel.
5. The table is still useful for deciding where to look next. Research coverage and betting exposure are badly mismatched:

| Sport | Share of core high-signal threads | Share of placed 90%+ misses (Oct 21–Dec 25) | Ratio |
|---|---|---|---|
| MLB | 54.2% | 0% (off-season) | n/a |
| NBA | 34.3% | 68.7% | 0.50 |
| NFL | 9.3% | 6.5% | 1.43 |
| NHL | 1.3% | 11.7% | 0.11 |
| NCAAB | 0.8% | 10.9% | 0.08 |
| NCAAF | 0% | 2.2% | 0 |

   NHL, NCAAB and NCAAF hold 2.1% of the usable threads and 24.8% of the missed 90%+ legs. NHL and NCAAB carried $99.45 of the $396.77 lost on December tickets (25.1%).
6. Three harvest defects, all cheap to fix: the main NFL analytics subreddit has no dated thread after 2026-05-05; r/HockeyAnalytics stops at 2022-08-15; and 200 high-signal core-sport threads were never read with their comments, although comments are where the leak audits sit.
7. Expectation should stay low. Of the 37 signals the earlier catalog brief drew from this harvest, none survived on legs as its thread stated it (one-sided 95% upper bound on the survival rate: 7.8%).

**Deliverables:** the audit spec, thresholds, schema and promotion rules are in sections 9 and 10; a prototype (not executed) and every program used are in `research/claude_architect/reports/CLA-201_scripts/`.

---

## 0. Scope, method and evidence tags

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. The harvest also holds soccer (82 threads), tennis (82) and MMA (85); they are counted once in section 3 to describe the harvest and are used nowhere else.

**Standing rules carried through.** Protected Picks stays enabled on every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Dabble slips are exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player; never drop to a tighter rung. Hit probability and calibration rank above quote EV. Nothing below changes any of these; the audit in section 9 steers research effort only.

**Tags.** [M] measured in this run from files on disk. [R] taken from an earlier report or its saved extract, not re-derived here. [D] arithmetic on other numbers. [H] my judgment.

**Tools.** `python3` and DuckDB are refused in this runner, so every number comes from single-line `jq` programs over JSON, JSONL and markdown. No database or parquet file was opened. The programs are in `CLA-201_scripts/README.md`.

**Walk-forward rule.** Every fitted quantity for a test date uses only legs from strictly earlier dates. Standard errors are clustered by slate date unless a row says otherwise.

**Limits that matter.**
- The harvest ran once, on 2026-12-26. Thread dates are used as-of, but which threads exist in the file and their scores (upvotes, comment counts) are as of the harvest. This is a small look-ahead in favour of the feature, and the feature still fails.
- 1,572 threads (30.8%) came from web search snippets and have no date. They are excluded from the as-of counts in 6.3 and included in tier counts; no sport changes tier either way.
- The tracked panel has three sports (NBA, NCAAB, NHL), so its tier contrast is NBA against the other two.

---

## 1. What "Harvest coverage" is

`catalog.md` is written by `harvest_reddit_alpha.py`. Its section "Harvest coverage" (heading at line 98, 400 subreddit rows at lines 102–501) is produced by the loop at `harvest_reddit_alpha.py:674-677`. It states no effect, no direction and no leg class.

The topic reached the queue because `research/claude_architect/auto_replenish.py:118-128` (line numbers as read at 02:27 PST) makes one "Walk-Forward Validation" brief from every `##` or `###` heading in five discovery files, including this catalog. Earlier briefs made the same way from status headings: "Not done", "Source status", "Not found", "Verdict", "Findings", "Gap context" [R]. The same catalog produced a brief for each of its other headings: section 1 (the umpire metric, CLA-199) and section 2 (the discoveries table, CLA-200) are written, and three list headings of the same kind as this one are queued behind it: "Top 120 scored threads", "Linked GitHub repositories", "Linked blogs / Substack / papers / datasets".

The content of the harvest was already screened in CLA-096 [R], which remarked that coverage is uneven. What had not been done:

1. test coverage itself as a predictor of leg outcomes (section 6);
2. set coverage against where the legs and the misses are (section 5);
3. check whether the harvest's score finds the threads that were later used (section 4);
4. relate coverage to how many ideas survived testing (section 7).

---

## 2. Data

| File | Rows | Use | Tag |
|---|---|---|---|
| `research/discovery/reddit_alpha/posts.jsonl` | 5,102 threads | Harvest audit, coverage counts | [M] |
| `reports/CLA-103_scripts/panel_trk.jsonl` | 25,712 tracked Kalshi legs, Dec 3–25 | Last pre-game ask, mid, production `cal_p`, result, game id | [R] extract, [M] tests |
| `reports/CLA-103_scripts/panel_plc.jsonl` | 7,676 placed contracts with an ask | Ask, `*PROT` flag, result | [R] extract, [M] tests |
| `reports/CLA-173_scripts/dec26.jsonl` | 1,265 legs, Dec 26 | Single-date holdout | [R] extract, [M] test |
| `reports/CLA-183_scripts/tails.jsonl` | 173,003 tail predictions at 0.90+ | As-of tail-total and alt-spread tables, six sports | [R] extract, [M] test |
| `reports/CLA-111_scripts/wf_legs.jsonl` | 487 graded Dabble legs with an engine probability | Dabble check | [R] extract, [M] test |
| `research/loss_autopsy/legs_all.jsonl` | 224 placed tickets, Dec 1–25; 8,392 graded ticket-legs | Miss and dollar attribution | [M] |
| CLA-096 report and `catalog_notes.md` | 37 registered signals | Idea-yield ledger | [R] |

---

## 3. Harvest audit [M]

### 3.1 By sport tag

| Sport tag | Threads | Score ≥ 12 | Score ≥ 25 | Comments captured | Body over 200 characters | Subreddits |
|---|---|---|---|---|---|---|
| MLB | 1,007 | 128 | 20 | 23 | 513 | 5 |
| NBA | 938 | 81 | 7 | 13 | 451 | 6 |
| NFL | 304 | 22 | 0 | 1 | 109 | 5 |
| NHL | 179 | 3 | 0 | 0 | 27 | 6 |
| NCAAB | 107 | 2 | 0 | 0 | 1 | 1 |
| NCAAF | 78 | 0 | 0 | 0 | 7 | 1 |
| **Six core sports** | **2,613** | **236** | **27** | **37** | **1,108** | **24** |
| Betting (generic) | 632 | 89 | 20 | 18 | 225 | 3 |
| Prediction markets | 575 | 47 | 3 | 3 | 222 | 4 |
| Multi-sport analytics | 143 | 20 | 2 | 2 | 45 | 1 |
| Quant / statistics | 246 | 2 | 0 | 0 | 81 | 6 |
| Other (354 subreddits) | 591 | 11 | 1 | 1 | 79 | 354 |
| Health | 53 | 0 | 0 | 0 | 14 | 2 |
| Soccer, tennis, MMA (excluded by rule) | 249 | 9 | 1 | 0 | 64 | 6 |
| **All** | **5,102** | **414** | **54** | **61** | | **400** |

- The six core sports are 51.2% of threads and 57.0% of the high-signal set.
- MLB and NBA together hold 209 of the 236 core high-signal threads (88.6%).
- Only 60 of 414 high-signal threads (14.5%) have comments. In the core sports 200 high-signal threads have none: MLB 105, NBA 69, NFL 21, NHL 3, NCAAB 2.
- NCAAB has one thread with a body longer than 200 characters. Its 107 threads are titles from a fan subreddit.

### 3.2 Recency of the main subreddits

| Subreddit | Threads | Dated | Latest dated thread | Reading |
|---|---|---|---|---|
| r/Sabermetrics | 683 | 642 | 2026-12-25 | Current |
| r/NBAanalytics | 588 | 572 | 2026-12-26 | Current |
| r/NFLstatheads | 162 | 122 | **2026-05-05** | Nothing from the 2026 season |
| r/nbadiscussion | 65 | 26 | 2026-02-21 | Stale |
| r/baseball | 40 | 8 | 2026-06-09 | Stale |
| r/HockeyAnalytics | 25 | 25 | **2022-08-15** | Four years stale |
| r/BaseballAnalytics | 21 | 21 | 2020-05-29 | Dead source |
| r/CollegeBasketball | 107 | 74 | 2026-12-23 | Current, but fan content |
| r/CFB | 78 | 71 | 2026-12-19 | Current, but fan content |

`harvest.log` shows the archive source returning errors or backing off on 13 of 68 calls, which is the likely cause of the stale subreddits [H].

### 3.3 Mis-tagged subreddits

These carry core-sport content but are tagged `other`, so they drop out of every per-sport count: r/CFBAnalysis (2 threads), r/hockeygoalies (4, one high-signal), r/collegehockey (2), r/EVbetting (6, one high-signal thread on an NBA prop projection), r/ParlayAPI (5), r/mlb (5). The fix is six entries in the harvester's `SUBREDDITS` map (four to a sport, r/EVbetting and r/ParlayAPI to `betting`).

### 3.4 Dates and score

- By year: 2026 2,536 threads (282 high-signal) · 2025 390 (64) · 2024 and earlier 604 (55) · undated 1,572 (13).
- Score quartiles: 1.55 / 3.55 / 6.95; 90th percentile 11.0; 99th 25.2; maximum 57.4. The "high-signal" cut of 12 keeps the top 8.1%.
- High-signal threads dated before the placed panel opens (Oct 21) / between Oct 21 and Dec 2 / from Dec 3: MLB 111 / 7 / 9 (1 undated) · NBA 69 / 0 / 12 · NFL 21 / 1 / 0 · NHL 2 / 1 / 0 · NCAAB 1 / 1 / 0 · NCAAF 0. No sport crosses a tier boundary during any test window.

---

## 4. Does the harvest's score find the useful threads? [M]

A thread counts as "used" if its id appears in the curated notes (`catalog_notes.md`) or in the CLA-096 signal register. There are 61 such threads.

| Score band | Threads | Used | Share used | With comments | Used, among those with comments |
|---|---|---|---|---|---|
| 25 and over | 54 | 28 | 51.9% | 47 | 25 |
| 12 to 25 | 360 | 27 | 7.5% | 13 | 6 |
| 6 to 12 | 1,163 | 4 | 0.34% | 1 | 1 |
| Under 6 | 3,525 | 2 | 0.06% | 0 | 0 |

- 55 of the 61 used threads (90%) sit in the high-signal 8.1%. The share used is 13.3% above the cut and 0.13% below it, a ratio of about 100. The score works as a triage filter and the cut of 12 does not need moving.
- In the 12-to-25 band, 6 of 13 threads with comments were used (46%) against 21 of 347 without (6.1%). Part of that gap is selection: comments were fetched for the top-ranked threads first. Part is real: two of the most useful items in the catalog came from comments, namely the leak a commenter found in the NFL totals ensemble and the drift and pitcher-deception findings on the umpire metric (`catalog.md:34-39` and row 4 of the discoveries table at `:63`).
- Used threads by harvest tag: betting 21, MLB 15, NBA 12, NFL 3, multi 3, prediction markets 3, other 2, NHL 1, soccer 1, NCAAB 0, NCAAF 0. A third of the useful material came from generic betting subreddits, not sport subreddits.
- Caveat: matching is by id string. A thread id that is also an ordinary word could be counted in error; none was found by eye among the 61.

---

## 5. Coverage against exposure [M]

### 5.1 Placed contracts asked at 0.90 or more (`panel_plc.jsonl`, unique settled contracts, Oct 21–Dec 25)

| Sport | Contracts | Share | Misses | Share of misses | Hit | Mean ask | Core high-signal threads | Share |
|---|---|---|---|---|---|---|---|---|
| NBA | 2,065 | 68.9% | 158 | 68.7% | 92.3% | 93.0% | 81 | 34.3% |
| NHL | 399 | 13.3% | 27 | 11.7% | 93.2% | 92.6% | 3 | 1.3% |
| NCAAB | 276 | 9.2% | 25 | 10.9% | 90.9% | 92.5% | 2 | 0.8% |
| NFL | 228 | 7.6% | 15 | 6.5% | 93.4% | 93.8% | 22 | 9.3% |
| NCAAF | 30 | 1.0% | 5 | 2.2% | 83.3% | 91.7% | 0 | 0% |
| MLB | 0 (9 contracts on Sep 23, no ask stored) | 0% | — | — | — | — | 128 | 54.2% |
| **All** | **2,998** | | **230** | | **92.3%** | | **236** | |

### 5.2 December tickets (`legs_all.jsonl`, 224 tickets, Dec 1–25)

| Sport | Unique contracts | Missed | Share of missed | At ask 0.90+: contracts · missed | Dollars lost, attributed | Share |
|---|---|---|---|---|---|---|
| NBA | 3,118 | 391 | 58.9% | 1,433 · 123 | $241.75 | 60.9% |
| NHL | 795 | 120 | 18.1% | 269 · 19 | $62.39 | 15.7% |
| NCAAB | 634 | 112 | 16.9% | 255 · 24 | $37.06 | 9.3% |
| NFL | 266 | 41 | 6.2% | 86 · 5 | $55.57 | 14.0% |
| **All** | **4,813** | **664** | | **2,043 · 171** | **$396.77** | |

- Dollar attribution: for each ticket with at least one missed leg and a negative result, the loss is split equally across its missed legs and summed by the sport of the missed leg. 223 of the 224 tickets had a missed leg.
- The ledger marks cashed-out tickets as wins [R]; the four tickets with a positive result are excluded from the dollar column, so $396.77 is the money lost on losing tickets, not net profit and loss.
- Tracked-panel counts for reference (legs asked 0.90+, Dec 3–25): NCAAB 5,420 (341 misses), NBA 3,631 (271), NHL 516 (41).

### 5.3 Reading

- NBA is half-covered relative to its share of misses, but in absolute terms it has 81 high-signal threads and has already been the subject of more than a dozen null walk-forward briefs [R]. More NBA threads are unlikely to help [H].
- NHL and NCAAB are the gap: 5 usable threads between them, no comments, against 22.6% of placed 90%+ misses and $99.45 of December losses.
- MLB coverage is large and currently idle. It becomes relevant when the 2027 season opens.
- A coverage gap says where the search has been thin. It does not say an edge exists there: section 6 shows the market price in the thin sports is as well calibrated as in NBA.

---

## 6. Walk-forward tests of coverage as a leg feature [M]

### 6.1 Definitions

```
core sport s      harvest tag in {mlb, nba, nfl, nhl, ncaab, ncaaf}
hi(s, t)          threads tagged s with alpha_score >= 12 and created_date < t
tier(s, t)        HI   if hi >= 50      (MLB 111-128, NBA 69-81 on every test date)
                  MID  if 10 <= hi < 50 (NFL 21-22)
                  THIN if hi < 10       (NHL 2-3, NCAAB 1-2, NCAAF 0)
x                 the input probability of a leg: market mid, ask, or production cal_p
tier offset       d_tier = the one-parameter logit shift that makes sum(sigmoid(logit(x) + d))
                  equal the hits, fitted on training legs of that tier with x >= 0.90
p_tier            sigmoid(logit(x) + d_tier)
comparators       raw x; pooled offset (one d for all legs); sport offset (one d per sport)
```

Hypothesis under test: thin coverage marks a market that is priced or modelled less well, so `p_tier` should score better than `x`, and better than the pooled offset.

Folds: tracked panel, test dates are the 6th date onward (Dec 8–25, 15 dates); placed panel, the 11th date onward (30 dates, a tier needs 50 training legs or it takes the pooled offset). Each test date trains on all earlier dates.

### 6.2 Tracked legs, market mid as input (mid ≥ 0.90; 6,131 test legs, 15 dates)

| Predictor | Brier | Difference from raw mid (SE) |
|---|---|---|
| Raw mid | 0.05653 | — |
| Pooled offset | 0.05654 | |
| **Coverage tier offset** | **0.05655** | **+0.00002 (0.00002)** |
| Sport offset | 0.05658 | |
| Continuous coverage slope (6.3) | 0.05656 | +0.00003 (0.00002) |

By tier and leg class:

| Cell | Legs · dates | Hit | Mid | Hit − mid (SE) | Brier, mid → tier | Difference (SE) |
|---|---|---|---|---|---|---|
| HI (NBA), all | 2,446 · 12 | 93.13% | 93.22% | −0.08 (0.48) | 0.06371 → 0.06374 | +0.00003 (0.00003) |
| THIN (NCAAB, NHL), all | 3,685 · 14 | 94.44% | 94.17% | +0.27 (0.40) | 0.05176 → 0.05178 | +0.00002 (0.00002) |
| HI · prop NO ceilings | 1,862 · 12 | 93.61% | 93.44% | +0.17 (0.66) | 0.05965 → 0.05969 | +0.00005 (0.00004) |
| HI · prop YES floors | 584 · 12 | 91.61% | 92.49% | −0.88 (0.62) | 0.07667 → 0.07663 | −0.00004 (0.00003) |
| THIN · prop NO ceilings (NHL points) | 234 · 9 | 93.16% | 92.14% | +1.02 (2.16) | 0.06421 → 0.06417 | −0.00004 (0.00021) |
| THIN · spread NO | 1,714 · 14 | 95.74% | 95.26% | +0.49 (0.39) | 0.04030 → 0.04035 | +0.00005 (0.00002) |
| THIN · spread YES | 269 · 13 | 96.65% | 94.99% | +1.66 (1.73) | 0.03182 → 0.03201 | +0.00020 (0.00010) |
| THIN · total NO | 646 · 12 | 92.11% | 92.99% | −0.89 (1.38) | 0.07225 → 0.07227 | +0.00002 (0.00007) |
| THIN · total YES | 731 · 13 | 92.61% | 92.83% | −0.22 (1.24) | 0.06764 → 0.06752 | −0.00011 (0.00012) |
| THIN · moneyline YES | 91 · 13 | 97.80% | 95.58% | +2.22 (1.37) | 0.02176 → 0.02193 | +0.00016 (0.00007) |

Reliability by mid band:

| Mid band | HI: legs · hit · mid · gap (SE) | THIN: legs · hit · mid · gap (SE) |
|---|---|---|
| 0.90–0.92 | 819 · 91.8% · 90.9% · +0.9 (0.8) | 901 · 90.8% · 90.8% · 0.0 (0.9) |
| 0.92–0.94 | 699 · 91.8% · 92.8% · −1.0 (1.0) | 815 · 93.4% · 92.7% · +0.6 (0.9) |
| 0.94–0.96 | 537 · 94.6% · 94.8% · −0.2 (1.0) | 684 · 93.9% · 94.7% · −0.9 (1.0) |
| 0.96–0.98 | 366 · 95.9% · 96.6% · −0.7 (0.9) | 1,005 · 97.9% · 96.8% · +1.1 (0.5) |
| 0.98+ | 25 · 100% · 98.1% · +1.9 | 280 · 98.2% · 98.2% · 0.0 (0.8) |

- Legs in the thin tier hit slightly above their mid and NBA legs slightly below it. THIN minus HI is +0.35 points with SE 0.62 (z 0.6) [D]: the market is not priced worse where coverage is thin.
- No cell improves by two standard errors; the best is NBA YES floors at −0.00004 (1.3 SE). Three cells get worse by two standard errors or more (spread NO, spread YES, moneyline YES), because the offset learned on earlier dates pulls a slightly under-priced group down.
- The sport offset, which nests the tier, is worse again here (0.05658) and within 0.00002 of the tier in the other two panels. Coverage adds nothing that sport does not, and sport adds nothing (as CLA-173 found [R]).

### 6.3 Continuous coverage by sport and market family

To give the feature more than two values, each dated thread was tagged with market families by keyword in title and body (rebounds, assists, threes, points, totals, spread, moneyline). For a leg in cell (sport, family) on date t:

```
cov_all(s, f, t) = number of dated threads tagged (s, f) with created_date < t
cv               = ln(1 + cov_all)
model            logit(p) = logit(x) + a + b * (cv - mean of cv in training)
```

`a` and `b` are refitted for each test date on earlier dates (two-parameter Newton fit). Cell values on the tracked panel: NBA assists 69–84 threads, NBA rebounds 63–76, NBA points 64–75, NBA threes 38–53, NHL points 8, NCAAB total 2–4, NCAAB spread 0–2, NCAAB moneyline 0.

| Input | Test legs | Brier, raw | Pooled offset | Coverage slope | Slope − raw (SE) | Slope − pooled (SE) | Sign of `b` across 15 folds |
|---|---|---|---|---|---|---|---|
| Market mid | 6,131 | 0.05653 | 0.05654 | 0.05656 | +0.00003 (0.00002) | +0.00002 (0.00002) | 2 positive, 13 negative (+0.023 to −0.049) |
| Production `cal_p` | 6,258 | 0.07277 | 0.07258 | 0.07244 | −0.00033 (0.00012) | −0.00014 (0.00010) | 15 positive (+0.063 to +0.106) |

- Against the mid the slope has no stable sign and the fit is worse.
- Against the model the slope is stable and positive: `cal_p` is more over-confident where coverage is thin. That is the NCAAB result in other words. The gain over a single pooled offset is 1.4 standard errors, and the adjusted model is still 0.00347 (SE 0.00082) worse than the mid.

### 6.4 Tracked legs, production `cal_p` as input (`cal_p` ≥ 0.90; 6,258 test legs, 15 dates)

| Predictor | Brier | Difference from raw `cal_p` (SE) |
|---|---|---|
| Raw `cal_p` | 0.07277 | — |
| Pooled offset | 0.07258 | |
| **Coverage tier offset** | **0.07241** | **−0.00036 (0.00012), z −3.0** |
| Sport offset | 0.07239 | |
| `min(cal_p, mid)` | 0.06915 | |
| Market mid | 0.06897 | |

| Tier | Legs · dates | Hit | `cal_p` | Hit − `cal_p` (SE) | Mid | Brier: `cal_p` → tier · mid | Tier − mid (SE) |
|---|---|---|---|---|---|---|---|
| HI (NBA) | 2,573 · 12 | 93.00% | 93.50% | −0.50 (0.50) | 93.00% | 0.06481 → 0.06483 · 0.06478 | +0.00005 (0.00009) |
| THIN | 3,685 · 14 | 91.48% | 94.58% | −3.10 (0.41) | 91.70% | 0.07833 → 0.07771 · 0.07190 | +0.00581 (0.00111) |

Reliability by model band, THIN tier:

| `cal_p` band | Legs | Hit | `cal_p` (gap, SE) | Tier-adjusted (gap) | Mid (gap) |
|---|---|---|---|---|---|
| 0.90–0.92 | 901 | 89.0% | 91.0% (−1.9, 1.0) | 87.0% (+2.0) | 89.4% (−0.4) |
| 0.92–0.94 | 1,004 | 88.9% | 92.6% (−3.6, 1.0) | 89.3% (−0.3) | 89.7% (−0.7) |
| 0.94–0.96 | 54 | 92.6% | 94.7% (−2.1, 3.4) | 92.3% (+0.3) | 93.9% (−1.3) |
| 0.96–0.98 | 1,293 | 94.5% | 97.3% (−2.8, 0.8) | 96.0% (−1.4) | 94.4% (+0.1) |
| 0.98+ | 433 | 93.3% | 98.7% (−5.4, 1.2) | 98.1% (−4.8) | 92.7% (+0.6) |

- The tier offset recovers 0.00036 of the 0.00380 gap between `cal_p` and the mid: 9.5% [D]. The same share as the per-sport cap measured in CLA-183 [R].
- A level shift cannot fix the top band: legs the model rates 98%+ hit 93.3%, and after the shift the model still says 98.1%. The mid says 92.7%.
- The rule already adopted, `min(cal_p, mid)`, scores 0.06915. The tier offset is 0.00327 (SE 0.00076) worse than it.

### 6.5 Placed legs, ask as input (ask ≥ 0.90; 2,773 test legs, 30 dates)

| Predictor | Brier | Difference from raw ask (SE) |
|---|---|---|
| Raw ask | 0.07109 | — |
| Pooled offset | 0.07110 | |
| **Coverage tier offset** | **0.07137** | **+0.00029 (0.00021)** |
| Sport offset | 0.07136 | |

| Tier | Legs · dates | Hit | Ask | Hit − ask (SE) | Brier, ask → tier | Difference (SE) |
|---|---|---|---|---|---|---|
| HI (NBA) | 1,892 · 26 | 92.13% | 93.00% | −0.88 (0.55) | 0.07194 → 0.07199 | +0.00005 (0.00010) |
| MID (NFL) | 220 · 7 | 93.64% | 93.86% | −0.22 (2.22) | 0.05933 → 0.06236 | +0.00304 (0.00222) |
| THIN | 661 · 17 | 92.13% | 92.49% | −0.35 (0.93) | 0.07256 → 0.07262 | +0.00006 (0.00011) |
| — NCAAB | 266 · 10 | 90.60% | 92.56% | −1.96 (0.80) | 0.08532 → 0.08539 | |
| — NHL | 378 · 14 | 93.39% | 92.51% | +0.88 (1.19) | 0.06216 → 0.06223 | |
| — NCAAF | 17 · 1 | 88.24% | 90.71% | −2.5 | | |

By leg class, tiers pooled:

| Class | Legs · dates · games | Hit | Ask | Hit − ask (SE by date · by game) | Brier, ask → tier | Difference (SE by date · by game) |
|---|---|---|---|---|---|---|
| `*PROT` YES props (protected floors) | 264 · 5 · 37 | 87.50% | 93.25% | −5.75 (0.76 · 2.33) | 0.11072 → 0.11058 | −0.00014 (0.00011 · 0.00017) |
| Standard YES props | 521 · 24 · 136 | 92.32% | 92.75% | −0.43 (1.09 · 1.18) | 0.07033 → 0.07054 | +0.00021 (0.00031 · 0.00026) |
| Standard NO props (NO ceilings) | 1,589 · 22 · 208 | 93.27% | 93.08% | +0.19 (0.65 · 0.72) | 0.06250 → 0.06296 | +0.00046 (0.00036 · 0.00018) |
| Spread NO | 144 · 14 · 124 | 94.44% | 92.53% | +1.91 (1.68 · 1.94) | 0.05326 → 0.05290 | −0.00037 (0.00019 · 0.00019) |
| Total NO | 88 · 10 · 72 | 90.91% | 92.21% | −1.30 (1.80 · 3.17) | 0.08183 → 0.08132 | −0.00051 (0.00025 · 0.00043) |
| Total YES | 132 · 14 · 102 | 86.36% | 92.51% | −6.14 (4.16 · 3.43) | 0.12121 → 0.12218 | +0.00097 (0.00070 · 0.00065) |

- **Protected floors.** `*PROT` YES props asked at 0.90+ hit 5.75 points under their ask on 264 legs. The date-clustered SE rests on 5 dates and is too small; clustered by game (37 games) it is 2.33, so z −2.5. The shortfall matches the `*PROT` premium effect reported in CLA-171 and CLA-178 [R]. It is not a coverage effect: 250 of the 264 legs are NBA, the best-covered sport in season. The tier offset changes their Brier by −0.00014 (SE 0.00017 by game). This does not touch the standing rule; `*PROT` stays mandatory on YES props, and the remedy for the shortfall is the price floor those briefs proposed.
- **NO ceilings.** Standard NO props hit their ask within 0.2 points. The tier makes them worse by 0.00046, which is 2.6 standard errors when clustered by game.
- **Game totals.** The two small improvements (spread NO, total NO) and the one loss (total YES) are each under two game-clustered standard errors on 88 to 144 legs.
- **NFL.** The MID tier is one sport with 220 legs on 7 dates. Its fitted offset swung between −0.80 and +0.10 logit units from fold to fold and cost 0.003 of Brier.

Reliability by ask band:

| Ask band | HI: legs · hit · ask · gap (SE) | THIN: legs · hit · ask · gap (SE) |
|---|---|---|
| 0.90–0.92 | 566 · 89.2% · 90.5% · −1.3 (1.0) | 230 · 93.0% · 90.5% · +2.6 (1.4) |
| 0.92–0.94 | 623 · 92.0% · 92.5% · −0.5 (0.9) | 229 · 89.1% · 92.6% · −3.5 (1.4) |
| 0.94–0.96 | 431 · 93.0% · 94.3% · −1.3 (1.0) | 162 · 94.4% · 94.3% · +0.1 (1.3) |
| 0.96–0.98 | 160 · 95.6% · 96.5% · −0.9 (1.6) | 39 · 94.9% · 96.2% · −1.3 (2.7) |
| 0.98+ | 112 · 99.1% · 98.4% · +0.7 (1.1) | 1 leg |

The THIN gaps alternate in sign from band to band, which is noise, not a level error an offset could remove.

### 6.6 Dec 26 holdout (one date, not used anywhere above)

Offsets fitted once on all 8,214 tracked legs at mid ≥ 0.90 from Dec 3–25, applied to Dec 26 legs with mid ≥ 0.90 and a quote narrower than 5c: 330 legs in 19 games (253 NBA, 77 NHL).

| | Legs · games | Hit | Mid | Brier: mid · pooled · tier · `cal_p` | Tier − mid (SE by game) |
|---|---|---|---|---|---|
| All | 330 · 19 | 94.55% | 93.10% | 0.05166 · 0.05165 · 0.05164 · 0.05129 | −0.00002 (0.00002) |
| HI (NBA) | 253 · 8 | 93.28% | 93.14% | 0.06249 · 0.06249 · 0.06250 · 0.06228 | 0.00000 (0.00002) |
| THIN (NHL) | 77 · 11 | 98.70% | 92.97% | 0.01605 · 0.01602 · 0.01596 · 0.01521 | −0.00009 (0.00003) |

The fitted offsets were −0.008 (HI) and +0.012 (THIN) in logit units, under a tenth of a point of probability at 93%. One date, so this confirms the size of the offsets and nothing more.

### 6.7 Tail-total boosters (as-of research tables, six sports)

Each sport's clusters (dates, season-weeks or games) were cut into five chronological blocks. For blocks 2 to 5 a sport offset was fitted on all earlier blocks and applied; results are grouped by coverage tier. This asks whether tail tables in thinly covered sports carry a correctable bias.

| Group | Test rows · clusters | Hit | Table probability | Hit − table (SE) | Brier, table → offset | Difference (SE) |
|---|---|---|---|---|---|---|
| All | 136,999 · 2,449 | 94.53% | 94.51% | +0.02 (0.12) | 0.05110 → 0.05111 | +0.00002 (0.00001) |
| HI | 72,294 · 665 | 93.51% | 93.54% | −0.03 (0.20) | 0.06025 → 0.06028 | +0.00003 (0.00002) |
| MID | 43,680 · 285 | 95.67% | 95.37% | +0.30 (0.13) | 0.04089 → 0.04089 | 0.00000 |
| THIN | 21,025 · 1,499 | 95.65% | 96.03% | −0.38 (0.19) | 0.04082 → 0.04083 | +0.00001 (0.00003) |
| MLB | 70,876 · 548 | 93.44% | 93.51% | −0.07 (0.20) | 0.06086 → 0.06090 | +0.00003 (0.00002) |
| NBA | 1,418 · 117 | 96.97% | 95.42% | +1.54 (0.65) | 0.02953 → 0.02935 | −0.00018 (0.00020) |
| NFL | 43,680 · 285 | 95.67% | 95.37% | +0.30 (0.13) | 0.04089 → 0.04089 | 0.00000 |
| NCAAB | 17,333 · 1,304 | 95.96% | 96.31% | −0.35 (0.21) | 0.03795 → 0.03797 | +0.00002 (0.00004) |
| NHL | 2,637 · 183 | 93.48% | 94.60% | −1.12 (0.57) | 0.06084 → 0.06080 | −0.00004 (0.00005) |
| NCAAF | 1,055 · 12 | 95.92% | 94.96% | +0.97 (0.71) | 0.03797 → 0.03799 | +0.00002 (0.00015) |

- Every sport's tail table is within about 1.5 points of its stated probability. The THIN tier runs 0.4 points over-stated (z −2.0); NFL runs 0.3 under-stated (z 2.3). Neither offset improves Brier out of sample.
- NHL "NO Over" tails hit 1.1 points under the table (z −2.0 on 183 dates). This is worth a line in the calibration tracker. It is one of six sport-level comparisons, so it is a watch item, not a finding.
- Caveat: NBA and NCAAB blocks are ordered by ESPN game id, which follows the schedule only approximately. The other four sports use true dates or season-weeks.

### 6.8 Dabble legs

Graded engine legs in `CLA-111_scripts/wf_legs.jsonl` (the engine's claimed probability is `pe`):

| League (tier) | Legs · dates | All: hit / claimed | Claimed 0.80+: legs · hit / claimed | Claimed 0.90+: legs · hit / claimed |
|---|---|---|---|---|
| NBA (HI) | 215 · 18 | 68.4% / 65.8% | 46 · 91.3% / 88.3% | 17 · 94.1% / 91.0% |
| NHL (THIN) | 272 · 22 | 72.1% / 72.2% | 53 · 90.6% / 87.8% | 30 · 100% / 92.0% |

Both leagues hit at or above the claim, and the thinly covered one is not worse. With 47 legs at 0.90+ nothing can be said about 16-leg slips: at a true 93% per leg a 16-leg slip wins 31% of the time, and telling 93% from 91% takes about 1,300 legs against a fixed benchmark, or about 2,600 per league to compare two leagues (two-sided 5%, 80% power) [D].

### 6.9 What these tests could have detected

- The Brier difference against the mid has a standard error of 0.00002. A gain of 0.00005, about 0.1% of the mid's Brier, would have shown at z 2.
- The THIN-minus-HI calibration gap has a standard error of 0.62 points, so a real difference of 1.3 points would have shown. The observed difference is +0.35 in the direction opposite to the hypothesis.
- For scale: an offset that moves each leg by 0.2 points moves a 16-leg joint probability from 31.3% to 32.4% on paper and, on this evidence, moves realised hits not at all [D].

---

## 7. Coverage and idea yield [R, D]

The CLA-096 register lists 37 signals drawn from the harvest. Statuses below are that report's own; two rows (R-28, R-33) were not re-read in this run.

| Sport | Threads | High-signal | With comments | Register signals | Dropped, no claim or method only | Parked, unmeasured or already in place | Shadow with measured leg support |
|---|---|---|---|---|---|---|---|
| MLB | 1,007 | 128 | 23 | 9 | 2 | 6 | 1 (plate-umpire index: about one point on floors, no leg contrast at z 2; later rejected in CLA-170) |
| NBA | 938 | 81 | 13 | 11 | 4 | 6 | 1 (YES floors on points and assists asked 0.90–0.96; found while refuting a thread claim) |
| NFL | 304 | 22 | 1 | 8 | 4 | 2 (+1 not re-read) | 1 (wind and NO Over ceilings; the brief author's transfer, not a thread claim) |
| NHL | 179 | 3 | 0 | 5 | 1 | 3 (+1 not re-read) | 0 |
| NCAAB | 107 | 2 | 0 | 3 | 1 | 1 | 1 (price anchor `min(cal_p, mid)`; evidence from generic betting threads) |
| NCAAF | 78 | 0 | 0 | 1 | 0 | 1 | 0 |

- **No thread claim survived on legs as stated.** The four shadow items are a by-product, a transfer, a method rule and a one-point effect. Zero of 37 gives a one-sided 95% upper bound of 7.8% on the chance that a harvested claim holds on our legs [D].
- **Yield does not rise with coverage.** Register signals per high-signal thread: MLB 0.07, NBA 0.14, NFL 0.36. MLB and NBA have 88.6% of core high-signal threads and 20 of 37 signals. Returns per thread fall quickly once a sport has a few dozen.
- Topics from this harvest that later walk-forward briefs tested and recorded as null or rejected: referee crews (CLA-148, CLA-156), umpire called-strike tendency (CLA-170) and the umpire metric itself (CLA-199), NHL power-play share and unit changes (CLA-152, CLA-153), quick hook (CLA-168), wind by park and barrel (CLA-167), three-point zone allowance (CLA-142), last-10 and half-life windows (CLA-189) [R, verdicts as recorded; not re-verified here].
- The sibling brief on the catalog's discoveries table (CLA-200, finished during this run) adds three more: the NBA Cup scrub rejected, positional defence null, crew chiefs null over four seasons. It also reports that cells picked from a back-test table regress fully on later dates, and that the NBA YES-floor cell counted as a shadow item above was −3.1 points (SE 1.8 by game) on a second extract [R]. That leaves the NBA row with no supported item at two standard errors.
- The strongest output of the harvest is negative: six independent builders report losing to the closing price [R]. That is evidence for the price anchor and against expecting the next 200 threads to contain a leg-level edge.

---

## 8. Verdict by leg class

| Leg class | Evidence | Verdict on a coverage feature |
|---|---|---|
| All 90%+ legs at the market price | 6.2, 6.3, 6.5, 6.6 | **Reject.** Worse or equal in every panel |
| Protected star floors (`*PROT` YES) | 6.5: 264 legs, Brier −0.00014 (SE 0.00017 by game) | **Reject.** The 5.75-point shortfall is a class effect inside the best-covered sport |
| YES floors, standard | 6.2: −0.00004 (0.00003); 6.5: +0.00021 (0.00026 by game) | **Reject** |
| NO ceilings | 6.2: +0.00005 (0.00004) NBA, −0.00004 (0.00021) NHL; 6.5: +0.00046 (0.00018 by game), worse | **Reject** |
| Right-tail breakouts | No separate panel; the NO-ceiling rows above are the same contracts | **Reject** (no evidence for) |
| Tail-total and spread boosters | 6.7: +0.00002 (0.00001) on 137,000 rows | **Reject** |
| Dabble 16-leg accuracy | 6.8: 47 legs at 0.90+ | **No evidence**; too few legs, and no sign of an effect |
| Combo multiplier efficiency | Not affected: a per-leg probability change of under 0.2 points changes no contract choice | **Not applicable** |
| Model `cal_p` in thin sports | 6.4: −0.00036, still +0.00327 behind `min(cal_p, mid)` | **Reject**; the price anchor already does this better |
| Pre-bet and post-mortem auditing | Sections 3–5 | **Keep as a research audit** (section 9) |

---

## 9. What to build: a harvest coverage audit

A weekly research-side table. It reads the harvest and the settled-leg extracts, writes one JSONL file, and is read by people and by the brief generator. No production module reads it. $0 at risk.

### 9.1 Feature definitions

```
Inputs
  posts      research/discovery/reddit_alpha/posts.jsonl
  placed     settled placed contracts with ask and result (same fields as CLA-103 panel_plc.jsonl)
  tickets    research/loss_autopsy/legs_all.jsonl (for dollars)
  window     the last 60 days of settled placed contracts

Per sport s in {nba, nfl, nhl, ncaab, ncaaf, mlb}
  threads            count of posts tagged s (after the tag fixes in 3.3)
  hi                 count with alpha_score >= 12
  hi_with_comments   count with alpha_score >= 12 and at least one captured comment
  unread_hi          hi - hi_with_comments
  latest_dated       max created_date over the sport's analytics subreddits
  staleness_days     run date - latest_dated
  placed_90          placed contracts in window with ask >= 0.90
  miss_90            of those, result = miss
  dollars_lost       sum over losing tickets of |ticket_pnl| * (missed legs in s / missed legs in ticket)
  cov_share          hi / sum of hi over the six sports
  miss_share         miss_90 / sum of miss_90
  cer                cov_share / miss_share        (coverage-to-exposure ratio; null if miss_share = 0)
```

### 9.2 Flags and thresholds

| Flag | Rule | Today |
|---|---|---|
| `UNDER_COVERED` | `miss_share >= 0.05` and `cer < 0.25` | NHL (0.11), NCAAB (0.08) |
| `NO_COVERAGE` | `hi = 0` and `placed_90 > 0` | NCAAF |
| `STALE` | sport in season and `staleness_days > 60` | NFL (r/NFLstatheads, 236 days), NHL (r/HockeyAnalytics, 1,595 days) |
| `UNREAD` | `unread_hi >= 20` | MLB (105), NBA (69), NFL (21) |
| `IDLE` | `placed_90 = 0` and sport out of season | MLB |
| `SATURATED` | `hi >= 50` and the last 10 walk-forward briefs for the sport were null | NBA [H] |

### 9.3 Actions attached to flags

1. `STALE`: re-pull the subreddit's "new" and "top year" listings through the listing source that worked on Dec 26, not the archive source that failed 13 times.
2. `UNREAD`: fetch comments for every core-sport thread with score ≥ 12 (200 outstanding), not only the top 40. Order by score.
3. `UNDER_COVERED` and `NO_COVERAGE`: add search queries for that sport's leg classes, for example NHL goalie confirmation, empty-net timing and power-play units; NCAAB totals and tempo models; NCAAF totals and weather. Any new subreddit name must be checked to exist before it is added; none is asserted here.
4. Tag fixes from 3.3 in the harvester's `SUBREDDITS` map.
5. `SATURATED`: stop opening NBA briefs from Reddit headings; the brief generator should skip them.
6. Brief generator: skip a heading when its section holds only a table or list and no sentence with a number, a comparison word or a leg class. Skip list to start with: "Harvest coverage", "Top 120 scored threads", "Linked GitHub repositories", "Linked blogs / Substack / papers / datasets", "Not done", "Source status", "Not found", "Verdict", "Findings", "Gap context". This is a change to `research/claude_architect/auto_replenish.py`, which is research tooling; it is proposed here, not made.

### 9.4 Pseudocode

```
def audit(posts, placed, tickets, run_date):
    core = {"nba","nfl","nhl","ncaab","ncaaf","mlb"}
    posts = [retag(p) for p in posts]                     # fixes from 3.3
    rows = {}
    for s in core:
        P = [p for p in posts if p.sport == s]
        H = [p for p in P if p.alpha_score >= 12]
        L = [c for c in placed if c.sport == s and c.ask >= 0.90 and c.date > run_date - 60d]
        rows[s] = dict(threads=len(P), hi=len(H),
                       hi_with_comments=sum(1 for p in H if p.top_comments),
                       latest_dated=max((p.created_date for p in P if p.created_date), default=None),
                       placed_90=len(L), miss_90=sum(1 for c in L if c.y == 0),
                       dollars_lost=attributed_loss(tickets, s))
    tot_hi   = sum(r["hi"] for r in rows.values())
    tot_miss = sum(r["miss_90"] for r in rows.values())
    for s, r in rows.items():
        r["cov_share"]  = r["hi"] / tot_hi if tot_hi else None
        r["miss_share"] = r["miss_90"] / tot_miss if tot_miss else None
        r["cer"]        = r["cov_share"] / r["miss_share"] if r["miss_share"] else None
        r["flags"]      = flags(r, in_season(s, run_date))
    return rows
```

A runnable version is `CLA-201_scripts/cla201_harvest_coverage_audit.py`. **It has not been executed** (Python is refused in this runner). Its `--selftest` must reproduce the golden values in the scripts README before anything else is trusted. It emits every field of 9.5 except `harvest_ts`, `signals_registered` and `signals_supported`, which come from the catalog header and the hand-kept idea ledger, and it does not compute the `SATURATED` flag, which needs the brief history.

### 9.5 Shadow-output schema

`research/discovery/reddit_alpha/harvest_coverage_audit.jsonl`, one row per sport per run:

| Field | Type | Meaning |
|---|---|---|
| `run_ts` | ISO-8601 string | When the audit ran |
| `harvest_ts` | ISO-8601 string | "Generated" stamp of the catalog used |
| `sport` | string | One of the six core sports |
| `threads`, `hi`, `hi_with_comments`, `unread_hi` | integer | Section 9.1 |
| `latest_dated` | date or null | Latest dated thread in the sport's analytics subreddits |
| `staleness_days` | integer or null | |
| `window_start`, `window_end` | date | Settled-contract window |
| `placed_90`, `miss_90` | integer | Placed contracts asked 0.90+ and their misses |
| `hit_90`, `ask_90` | number | Hit rate and mean ask of those contracts |
| `dollars_lost` | number (dollars) | Attributed loss on losing tickets in the window |
| `cov_share`, `miss_share`, `cer` | number or null | Section 9.1 |
| `flags` | array of strings | Section 9.2 |
| `signals_registered`, `signals_supported` | integer | Running idea ledger (section 7) |
| `audit_version` | string | `cla201-v1` |

No leg-level field is proposed. A per-leg `harvest_cov` value was tested in section 6 and adds nothing; logging it would only add a column that invites reuse.

---

## 10. Promotion criteria

### 10.1 The audit (research tooling)

Adopt as a weekly job when all hold:

1. The self-test reproduces the golden values: 5,102 threads; 2,613 core; 414 high-signal; 236 core high-signal; per-subreddit counts equal to `catalog.md:102-501`.
2. Flags are identical on two consecutive runs over an unchanged harvest.
3. Nothing under `engine/`, `models/` or `research/live_snipe/` imports or reads the output.

Judge it after eight weeks on two counts: how many briefs were opened for flagged sports, and whether any reached the leg-level bar in 10.2.

**Stop rule.** If 300 further high-signal threads are read with comments in the under-covered sports and no signal reaches the 10.2 bar, stop harvesting Reddit for those sports. Zero survivors from 300 threads would put the per-thread survival rate under 1% at 95% confidence (rule of three) [D].

### 10.2 Any signal the audit leads to

The usual bar, restated so the audit's output is judged the same way as everything else:

- strictly pre-game inputs with a recorded availability time;
- at least 500 test legs in at least 60 games and 15 dates;
- Brier better than the market mid (or `min(cal_p, mid)` for model legs) with z ≤ −2 clustered by game and by date;
- same sign in at least two of three chronological blocks;
- $0 at risk in shadow until a separate brief approves a dollar stake.

### 10.3 Re-opening the leg feature

Coverage as a leg feature is rejected. Re-open only if a forward panel shows all of:

- at least 10,000 test legs at mid ≥ 0.90 on at least 40 dates, with at least four sports present so that the tier is not one sport;
- Brier against the mid lower by 0.0003 or more, z ≤ −3 by date and ≤ −2 by game;
- better than a per-sport offset with z ≤ −2;
- same sign in three of four chronological quarters.

Today's values: +0.00002 against the mid (z about +1) and 0.00000 against the sport offset. None of the four conditions is met.

---

## 11. Reproduction and files

All under `research/claude_architect/reports/CLA-201_scripts/`:

| File | Rows | What it is |
|---|---|---|
| `README.md` | | Every `jq` program used, golden values, traps |
| `wf_trk_mid.jsonl` | 6,131 | Tracked test legs, mid input: pooled, tier and sport offsets (6.2) |
| `wf_trk_mod.jsonl` | 6,258 | Same, `cal_p` input (6.4) |
| `wf_plc_ask.jsonl` | 2,773 | Placed test legs, ask input (6.5) |
| `wf_tails.jsonl` | 136,999 | Tail predictions with the walk-forward sport offset (6.7) |
| `thread_tags.jsonl` | 2,325 | Dated threads with sport and market-family tags (6.3) |
| `wf_cov_mid.jsonl`, `wf_cov_mod.jsonl` | 6,131 / 6,258 | Continuous coverage slope, per-fold `a` and `b` (6.3) |
| `cla201_harvest_coverage_audit.py` | | Prototype of section 9. Not executed |

**Checks made.**
- Per-subreddit counts recomputed from `posts.jsonl` match the catalog table for the nine subreddits checked (for example r/Sabermetrics 683 / 123 / 23, r/NFLstatheads 162 / 16 / 1).
- The dollar attribution sums to the ticket total: $241.75 + $62.39 + $55.57 + $37.06 = $396.77.
- The tier and sport offsets coincide for NBA and NFL, as they must when a tier is one sport.
- The first version of one bucket table pooled two panels by mistake; it was re-run per panel and only the per-panel tables appear above.

**Not done.**
- Game-clustered standard errors outside the placed-leg class table (6.5); the tracked-panel tables are clustered by date only.
- Any test on MLB placed legs: none has a stored ask this season.
- Re-reading the later walk-forward reports cited in section 7; their verdicts are quoted as recorded.
- The two register rows R-28 and R-33.
