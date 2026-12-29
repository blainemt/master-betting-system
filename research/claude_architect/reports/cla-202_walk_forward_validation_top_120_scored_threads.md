# CLA-202 — Walk-Forward Validation: "Top 120 scored threads" (Reddit alpha catalog)

Claude Architect, Worker 2 · written 2026-12-27 (PT) · research only, $0 at risk

Reference input: `research/discovery/reddit_alpha/catalog.md`, lines 503–626 (state at 02:22 PT, file generated 2026-12-26 18:19 PT).

---

## 0. Verdict

**The ranked thread table is rejected as a source of new leg-accuracy signals. One audit practice drawn from it goes to shadow; one reporting rule is adopted. No stake, gate or selection change is proposed.**

The topic is a heading, not a hypothesis: a keyword-scored list of 120 Reddit threads. I classified all 120, mapped each to earlier tests in this repo, and ran new chronological tests on the claims nobody had tested. Results:

| # | Item (source rows of the table) | Test on our legs | Verdict |
|---|---|---|---|
| 1 | The table itself as a source of leg signals | 120 rows: 59 have no leg mapping, 19 are outside the six sports, 11 need data not on disk, 31 were testable. Of those 31, none produced a rule that raises the hit rate of 90%+ legs beyond what the Kalshi mid already gives | **Reject** as a signal source. Keep as an index |
| 2 | "Bet only when independent estimators agree" (row 1) | Model-and-mid agreement at 0.90+: +3.0 pp hit rate over model-only in NCAAB, +0.1 NBA, +1.1 NHL; against mid-only the gain is zero after price level. Dec 26 holdout: no gain (NBA, NHL) | **Reject** as a new gate. It duplicates the price anchor already in force |
| 3 | "Bootstrap says 88% confidence my record is real" (row 5) | Cells that cleared 88% confidence on earlier dates: +3.3 pp before, −1.7 pp after (SE 1.5). Cells "confidently bad": −3.3 before, +0.7 after | **Reject** track-record confidence as promotion or veto evidence |
| 4 | "Results tell you everything; closing-line value is training wheels" (row 14) against "trust closing-line value over the record" (rows 95, 103, 108) | Pooled record equals pooled closing-line value in every sport (NBA −1.5 vs −1.5 pp); its error is 3–10 times smaller; a cell's own record predicts its later record worse than a constant | **Shadow**: grade the post-mortem on closing-line value first. Row 14's claim rejected |
| 5 | Resampling a pick ledger row by row (row 5) | On our ticket ledger, row-level errors understate the true error by 1.8–2.2 times because legs repeat across tickets | **Adopt** as a reporting rule: unique legs, game-clustered errors |
| 6 | The catalog's ranking score | Top 10 rows: 8 of 10 leg-mappable. Rows 61–120: 15 of 60. A fixed alternative score finds 25 mappable rows in its top 40 against 21 | **Shadow**, low priority (tooling only) |

Standing rules are untouched: Protected Picks stays enabled on every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a ceiling rung at its exposure cap is replaced by a different player, never by a tighter rung.

Three things the reader should know before relying on this:

- All tests ran as inline `jq`; Python and DuckDB are refused in this runner. The prototype code in section 8 has **not been executed**.
- The leg panels cover Dec 3–25 2026 and hold NBA props, NCAAB lines and NHL points only. NFL, NCAAF and MLB have no tracked panel; they appear only among placed legs (228, 30 and 0 legs at 0.90+ [R, CLA-103]).
- The 120 thread labels are my judgment from titles and harvested text. Half the threads (60) have no captured comments, none below rank 79.

---

## 1. What the topic is

`research/claude_architect/auto_replenish.py` turns each heading of a discovery note into a "Walk-Forward Validation: <heading>" brief [R, CLA-183]. This brief's `gen_key` is `disc:reddit_alpha/catalog.md:top_120_scored_threads|0`. The section under that heading is a table of rank, score, subreddit, date, title and link types. It states no hypothesis.

The score is a keyword count (`harvest_reddit_alpha.py:412-445`): points for words such as "model", "built", "github", "calibrat", "clv", "umpire" (lexicon at `:95-121`), plus 5 per GitHub link, 3 per blog or paper link, a capped bonus for upvotes and comments, and 1.5 for a long post. It measures how much a post talks about models and data. It does not measure whether a claim is testable or true.

Earlier coverage of the same catalog:

| Brief | Scope | Outcome |
|---|---|---|
| CLA-096 | Whole catalog, with Python | A catalog of candidate signals (R-01 to R-37) and nine tests; price anchor, NFL wind and an NBA floor cell kept in shadow |
| CLA-199 | Section 1 (umpire metric) | Rejected, per the CLA-200 summary note; I did not read that report |
| CLA-200 | Section 2 (35 curated rows) | Scorecard; crew-chief, NBA Cup and positional-defence nulls; a back-tested cell table has no forward value |
| CLA-201 | Coverage table | Finished during this run. Per its summary note: coverage tier null against mid, ask and tails; the score cut at 12 separates used from unused threads |
| CLA-203, 204 | Link lists | Queued at the time of writing |

So this brief's job was the residue: threads in the top 120 that the earlier briefs did not test, plus the table as an object (is its ranking useful).

Evidence tags: **[M]** measured in this run · **[R]** from an earlier report or its saved extract · **[C]** a claim in a thread, not verified · **[D]** arithmetic on other numbers · **[H]** my judgment.

---

## 2. Data and method

| Panel | Rows | Content | Used for |
|---|---|---|---|
| `CLA-103_scripts/panel_trk.jsonl` | 25,712 | Tracked Kalshi legs, Dec 3–25: last pre-game ask, mid, production `cal_p`, result, date, game | Agreement gate (4.1), confidence gate (4.2) |
| `CLA-090_scripts/legs_fl.jsonl` | 25,712 | Same legs with first and last pre-game quote | Closing-line value (4.3) |
| `CLA-103_scripts/panel_plc.jsonl` | 7,676 | Unique placed legs with ask, `prot` flag, result (Sep–Dec 25) | Class tables (5), error clustering (4.2) |
| `CLA-177_scripts/tl.jsonl` | 16,603 | Ticket-leg rows of 528 graded tickets | Ledger duplication (4.2) |
| `CLA-188_scripts/dv_rows.jsonl` | 22,573 | Legs asked 0.80+ with a bid, Dec 3–26 | Dec 26 holdout (4.1) |
| `CLA-111_scripts/wf_legs.jsonl` | 962 | Graded Dabble legs with anchor and model probabilities | Dabble (4.4) |
| `reddit_alpha/posts.jsonl` | 5,102 | Thread text, comments, score | Census (3) |

Terms used throughout:

- **Ask**: the price to buy a leg on Kalshi, as a probability. **Mid**: the midpoint of bid and ask. **`cal_p`**: the production model's calibrated probability.
- **Gap**: realized hit rate minus the stated probability, in percentage points (pp). A negative gap means the number was too high.
- **Closing-line value**: last pre-game Kalshi mid minus the ask at the first recorded quote, in pp. It is measured against Kalshi's own close, not a sportsbook's.
- **Cell**: sport × market × side × price band (0.85–0.90, 0.90–0.95, 0.95+).
- **Windows**: W1 is Dec 3–14, W2 is Dec 15–25. Rolling folds train on all dates through Dec 9, 13, 17 or 21 and test on the next four days.

Every feature uses only information dated before the leg's game. Thresholds were fixed before looking at test windows (0.90 for the 90%+ set, 0.88 for the confidence gate because that is the figure in the thread). Standard errors are clustered by date or game as stated; a cluster error from fewer than about ten clusters is unreliable and I say so where it applies.

---

## 3. Census of the 120 rows

Labels are in `CLA-202_scripts/labels.psv` (one line per row: rank, thread id, scope, type, outcome, briefs that tested it). Counts below are computed from that file [M on H labels].

**Scope.** S6 = one of the six core sports. GEN = general betting method that applies to our legs. XS = excluded sport (soccer, tennis, table tennis, KBO, World Cup, college baseball). PM = prediction markets outside sport. OFF = off topic.

**Outcome.** RULE = a lesson our data confirms and that is already in force. LEAD = something survived in shadow. NULL = tested on our data, no gain. NEW = first tested in this brief. NODATA = maps to a leg, but the data is not on disk. NOLEG = nothing that maps to a leg. EXCL = excluded by scope.

| Rank band | n | S6 | GEN | XS | PM | OFF | RULE | LEAD | NULL | NEW | NODATA | NOLEG | EXCL | Leg-mappable | Share |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1–10 | 10 | 6 | 1 | 2 | 1 | 0 | 3 | 1 | 1 | 1 | 2 | 0 | 2 | 8 | 80% |
| 11–30 | 20 | 9 | 5 | 4 | 2 | 0 | 4 | 0 | 2 | 1 | 3 | 5 | 5 | 10 | 50% |
| 31–60 | 30 | 24 | 2 | 3 | 1 | 0 | 2 | 0 | 4 | 1 | 2 | 18 | 3 | 9 | 30% |
| 61–120 | 60 | 39 | 6 | 9 | 3 | 3 | 1 | 0 | 7 | 3 | 4 | 36 | 9 | 15 | 25% |
| All | 120 | 78 | 14 | 18 | 7 | 3 | 10 | 1 | 14 | 6 | 11 | 59 | 19 | 42 | 35% |

"Leg-mappable" is RULE + LEAD + NULL + NEW + NODATA.

By type: 39 quantified claims, 11 method posts, 19 descriptive metrics, 36 tools or apps, 15 with no content to test. Thirty-five titles are self-announcements ("I built", "introducing", "released") [M].

By sport tag among the 78 six-sport rows: MLB 42, NBA 24, betting 7, NFL 2, multi 2, prediction markets 1. **No NHL, NCAAB or NCAAF subreddit thread reaches the top 120** (one college-basketball metric sits in an NBA subreddit). Dates run from 2012 to Dec 26 2026; 90 of the 120 are from 2026 and 22 from December 2026 [M].

What the census shows:

1. **The score does rank usefulness, weakly.** The leg-mappable share falls from 80% in the top ten to 25% in rows 61–120.
2. **Below rank 30 the table is mostly tools.** Rows 31–120 hold 32 of the 36 tool posts and 54 of the 59 rows with no leg mapping.
3. **Sixteen percent is out of scope.** The 19 excluded rows include ranks 2, 4, 13, 15 and 16.
4. **The ten RULE rows all point the same way.** They are negative results or method lessons (about 1,000 configurations failed out of sample; ten Polymarket strategies failed; "predict the close"; a leak found in the top-ranked thread). Each agrees with the price-anchor rule this repo already measured [R, CLA-096, CLA-103, CLA-184].
5. **The one LEAD is weak.** Row 10 (umpire metric) left an outcome-level umpire index in shadow for 2027 [R, CLA-096]; the pitch-level version was rejected [R, CLA-170] and so was the sibling brief's test, per its summary note.

### 3.1 Does a different score rank better?

I wrote one alternative score before computing anything, then compared the two on the 120 labelled rows. "Leg-relevance score" (exact definition in section 8.3): +3 six-sport or betting subreddit, −4 excluded-sport words, +2 a stated sample size, +2 a market benchmark word (closing line, Brier, calibration), +2 a validation word (walk-forward, holdout, leak), +1 prop or line vocabulary, −3 tool words in the title.

| Selection | Leg-mappable | RULE, LEAD or NEW | Excluded sport |
|---|---|---|---|
| Top 20 by catalog score | 13 | 7 | 6 |
| Top 20 by leg-relevance score | 13 | 9 | 3 |
| Top 40 by catalog score | 21 | 12 | 9 |
| Top 40 by leg-relevance score | 25 | 14 | 6 |
| Threads before Jul 1 2026 (67 rows, 27 mappable): top 15 by catalog / leg-relevance | 11 / 11 | 6 / 5 | 3 / 2 |
| Threads from Jul 1 2026 (53 rows, 15 mappable): top 15 by catalog / leg-relevance | 6 / 9 | 4 / 7 | 5 / 3 |

Base rate: 42 of 120 mappable (35%). The alternative is no better on early threads and somewhat better on later ones (9 of 15 against 6 of 15). Four extra rows in a top 40 is a small gain on labels I assigned myself, so this is a shadow item, not a finding. The clearest fix needs no score: **drop excluded sports before ranking.** A −4 penalty still left three soccer threads in the alternative top 20.

---

## 4. Claims not tested before

### 4.1 Agreement gate: "only bet when independent estimators agree" (row 1, thread 1r21vru)

**Claim [C].** A 50-model NFL totals ensemble bets only when its top three models agree: 171–119 over 290 picks. The author also reports that 95–100% model confidence under-performs moderate confidence. A commenter found ranking leakage and hindsight bin selection in the pipeline [R, CLA-096].

**Our analogue.** We have two estimators per leg: the production model `cal_p` and the Kalshi mid. Agreement gate: both at 0.90 or higher. No parameter is fitted, so the walk-forward check is the same rule on two windows and a holdout date.

**Realized hit rate of the 90%+ set under each rule, Dec 3–25 [M].**

| Sport | Rule | Legs | Hit % | Claimed % | Gap pp |
|---|---|---|---|---|---|
| NBA | model ≥ 0.90 | 3,145 | 93.1 | 93.5 | −0.4 |
| NBA | mid ≥ 0.90 | 2,992 | 93.1 | 93.2 | −0.1 |
| NBA | both | 2,944 | 93.2 | 93.2 (mid) | 0.0 |
| NCAAB | model ≥ 0.90 | 4,638 | 91.6 | 94.6 | −3.0 |
| NCAAB | mid ≥ 0.90 | 4,821 | 94.3 | 94.2 | +0.1 |
| NCAAB | both | 3,510 | 94.6 | 94.7 (mid) | −0.1 |
| NHL | model ≥ 0.90 | 542 | 91.1 | 92.5 | −1.4 |
| NHL | mid ≥ 0.90 | 401 | 92.3 | 92.1 | +0.2 |
| NHL | both | 398 | 92.2 | 92.1 (mid) | +0.1 |

**Agreement cells by window [M].** Standard error of the gap to the mid is clustered by date.

| Sport | Cell | Window | Legs | Hit % | Model % | Mid % | Hit − mid (SE) | Brier, model | Brier, mid |
|---|---|---|---|---|---|---|---|---|---|
| NBA | both | W1 | 1,403 | 92.6 | 93.6 | 93.2 | −0.63 (0.51) | 0.06832 | 0.06834 |
| NBA | both | W2 | 1,541 | 93.8 | 93.8 | 93.3 | +0.49 (0.65) | 0.05830 | 0.05828 |
| NBA | model only | W1 | 89 | 93.3 | 90.4 | 89.3 | +3.98 (2.29) | 0.06359 | 0.06455 |
| NBA | model only | W2 | 112 | 90.2 | 90.5 | 89.2 | +0.96 (2.42) | 0.08855 | 0.08843 |
| NBA | mid only | W1 / W2 | 18 / 30 | 88.9 / 90.0 | 89.6 / 89.5 | 90.3 / 90.4 | too few | | |
| NCAAB | both | W1 | 2,292 | 94.7 | 94.8 | 94.6 | +0.13 (0.77) | 0.05037 | 0.04943 |
| NCAAB | both | W2 | 1,218 | 94.5 | 95.4 | 94.9 | −0.35 (0.77) | 0.05168 | 0.05119 |
| NCAAB | model only | W1 | 707 | 82.5 | 93.1 | 83.7 | −1.24 (1.55) | 0.15695 | 0.13697 |
| NCAAB | model only | W2 | 421 | 81.5 | 93.4 | 82.7 | −1.21 (1.64) | 0.16567 | 0.14666 |
| NCAAB | mid only | W1 | 857 | 93.2 | 83.3 | 92.9 | +0.34 (0.59) | 0.07561 | 0.06271 |
| NCAAB | mid only | W2 | 454 | 93.4 | 82.3 | 93.1 | +0.26 (0.71) | 0.07636 | 0.06127 |
| NHL | both | W1 | 340 | 90.9 | 93.1 | 92.1 | −1.18 (1.51) | 0.08360 | 0.08341 |
| NHL | both | W2 | 58 | 100.0 | 93.5 | 92.6 | 4 dates only | | |
| NHL | model only | W1 | 125 | 88.8 | 90.7 | 88.8 | +0.05 (2.00) | 0.09952 | 0.09871 |
| NHL | model only | W2 | 19 | 84.2 | 90.8 | 89.0 | too few | | |

**Dec 26 holdout** (`dv_rows.jsonl`, legs asked 0.80+ with a bid; NBA and NHL only, no NCAAB rows) [M]:

| Sport | Cell | Legs | Games | Hit % | Mid % |
|---|---|---|---|---|---|
| NBA | both | 254 | 8 | 93.3 | 93.2 |
| NBA | model only | 23 | 7 | 91.3 | 88.9 |
| NHL | both | 77 | 11 | 98.7 | 93.0 |
| NHL | model only | 17 | 10 | 100.0 | 89.1 |

**Reading.**

- Against model-only selection the gate helps where the model is wrong: NCAAB legs the model rates 93% and the mid 83% hit 82.1% (1,128 legs, both windows). The gate removes them. This is the known NCAAB over-confidence [R, CLA-103], not a new effect.
- Against mid-only selection the gate adds nothing. The 1,311 NCAAB legs it removes (mid ≥ 0.90, model below) hit 93.3% against a mid of 93.0%. They are calibrated legs, discarded because of a model that is worse there (Brier 0.076 against 0.062).
- In NBA the two estimators are not independent: `cal_p` is never more than 7 pp from the mid [R, CLA-090]. "Agreement" there is close to a tautology, and the table shows it (2,944 of 3,145 legs pass).
- The holdout date shows no gain in NBA or NHL. It has no NCAAB, which is where the in-sample gain came from.
- The thread's second remark, that extreme confidence under-performs, is already handled: model cap 0.95 in `engine/alt_ladder.py:41` and the measured 97%+ band [R, CLA-096 R-17, CLA-183].

**Verdict: reject as a new gate.** The useful part is the existing rule "never rate a leg above the mid" (`min(cal_p, mid)`, [R, CLA-184]). A two-vote AND gate is that rule plus an unjustified cut of calibrated legs.

### 4.2 Track-record confidence: "bootstrap says 88%" (row 5, thread 1tc3o7h)

**Claim [C].** 421 settled NBA and MLB picks at mean decimal odds 2.94 hit 42.8%. A bootstrap of profit gives mean ROI +8.6%, 95% interval −5.4% to +22.4%, and P(ROI > 0) = 0.885. The poster asks what is missing. The post also reports an "auto-parlay" tier of 86 picks at 25% and says the results are in-sample.

**Check of the arithmetic [D].** The interval implies a standard error of 7.1 points, so z = 8.6 / 7.1 = 1.21 and the normal probability is 0.887. The bootstrap is a z of 1.2 on picks treated as independent.

**Test A: does 88% confidence on a record predict the next window?** For each cell with at least 100 legs through the training date, I computed the mean gap and its P(gap > 0) the same way (normal approximation, legs independent), then measured the same cell over the next four days (at least 20 legs). Four folds, 96 cell-folds [M]. Test errors are clustered by cell-fold; training windows overlap, so cell-folds are not independent.

| Reference | Training verdict | Cell-folds | Training gap pp (legs) | **Test gap pp (SE)** | Test legs | Cell-folds positive in test |
|---|---|---|---|---|---|---|
| Mid | P ≥ 0.88 "confidently good" | 7 | +3.31 (1,324) | **−1.70 (1.48)** | 470 | 71% |
| Mid | in between | 83 | −0.03 (27,768) | +0.22 (0.34) | 6,581 | 57% |
| Mid | P ≤ 0.12 "confidently bad" | 6 | −3.32 (1,460) | **+0.69 (1.05)** | 389 | 67% |
| Ask | P ≥ 0.88 | 4 | +2.44 (664) | **−3.77 (2.85)** | 226 | 50% |
| Ask | in between | 68 | −0.68 (18,336) | −0.95 (0.40) | 4,754 | 46% |
| Ask | P ≤ 0.12 | 24 | −2.11 (11,552) | **−0.56 (0.53)** | 2,460 | 46% |

With date-clustered training errors the picture is the same: against the mid, 7 "good" cell-folds go from +3.31 to −1.70 and 8 "bad" ones from −2.80 to +1.41 (SE 0.94).

Two readings:

- **No persistence.** Cells that looked good did not stay good; cells that looked bad did not stay bad. Against the ask, the "confidently bad" cells did slightly better afterwards (−0.56) than the unremarkable ones (−0.95).
- **The count is what chance gives.** If the mid were exactly right and cells independent, 12% of cell-folds, about 11.5, would clear each threshold. Observed: 7 and 6.

This agrees with two earlier measurements made differently: drift alerts on the mid were right 52.2% of the time [R, CLA-116], and the best three back-tested cells went from +4.4 to −0.8 [R, CLA-200].

**Test B: are the picks independent?** Two ledgers, legs asked at 0.90+ [M]. The statistic is hit rate minus ask.

| Ledger | Rows | Unique legs | Hit % | Ask % | Gap pp | SE, independent | SE by leg | SE by date | SE by game |
|---|---|---|---|---|---|---|---|---|---|
| Unique placed legs (`panel_plc`) | 2,998 | 2,998 | 92.3 | 93.0 | −0.64 | 0.48 | — | 0.48 | 0.55 |
| Ticket-leg rows (`tl.jsonl`, 285 tickets) | 5,292 | 3,061 | 91.5 | 92.9 | −1.40 | 0.38 | 0.68 | 0.66 | 0.82 |

- On unique legs, treating legs as independent is nearly right: game clustering raises the error by 15% (variance factor 1.31).
- On ticket-leg rows it is wrong by a factor of 1.8 (by leg) to 2.2 (by game). The same shortfall reads as z = −3.7 from rows and z = −1.7 clustered by game.
- The row-level gap (−1.40) is twice the unique-leg gap (−0.6) because missed legs sit on more tickets: 1.91 copies per missed leg against 1.71 per hit leg [M]. This matches the duplication finding in CLA-106 [R].

The thread's ledger has the same structure (an auto-parlay tier built from the same picks), so its 88% is overstated before any question of in-sample selection.

**Verdict: reject** a bootstrap or z-score on a class's record as evidence to promote or veto that class at these sample sizes. **Adopt** the reporting rule in section 8.2: statistics on unique legs, errors clustered by game, and the mid as the reference.

### 4.3 Closing-line value against the record (rows 14, 39, 69, 95, 103, 108)

**Claims [C].**

- Row 14 (1r2hqhh): a professional never tracks closing-line value; "over a large enough sample, your actual results tell you everything."
- Row 95 (1yrg6bw): 458 picks, closing-line value +2.08%, record +30.6 units against +9 expected; "how many picks before you trust your number?"
- Row 108 (1yndpk0): an NBA threes and assists model beats the close on Kalshi, but spreads and fees consume the edge.
- Rows 39, 69, 103: mechanics of grading against a close (missing closes, props closes, segment noise).

**Check of row 95 [D].** At about +130 a one-unit pick has a standard deviation near 1.14 units, so 458 picks give 24.4 units. The 21.6-unit excess is 0.88 standard deviations: ordinary luck, as the poster's own simulation said.

**Test A: is the close right inside every price-move bucket?** Legs whose first quoted ask was 0.90 or higher (10,052 legs). Move = last pre-game mid minus first mid. If the close is calibrated in each bucket, the realized edge against the entry price equals the closing-line value. Standard errors clustered by date [M].

| Sport | Mid move | Legs | First ask % | Closing mid % | Hit % | Hit − close (SE) | Record vs entry pp | Closing-line value pp |
|---|---|---|---|---|---|---|---|---|
| NBA | down 3+ pp | 148 | 92.8 | 86.5 | 85.1 | −1.4 (3.3) | −7.7 | −6.3 |
| NBA | down 1–3 | 764 | 93.7 | 90.8 | 91.5 | +0.7 (0.9) | −2.2 | −3.0 |
| NBA | flat | 1,876 | 93.9 | 92.6 | 92.9 | +0.2 (0.5) | −1.1 | −1.3 |
| NBA | up 1–3 | 875 | 93.0 | 93.1 | 92.6 | −0.5 (0.7) | −0.5 | +0.1 |
| NBA | up 3+ | 68 | 91.7 | 93.7 | 86.8 | −7.0 (4.3) | −5.0 | +2.0 |
| NCAAB | down 3+ | 171 | 93.1 | 86.8 | 84.8 | −2.0 (3.0) | −8.3 | −6.3 |
| NCAAB | down 1–3 | 1,145 | 94.3 | 91.0 | 89.8 | −1.2 (0.8) | −4.5 | −3.3 |
| NCAAB | flat | 2,976 | 95.6 | 93.8 | 94.4 | +0.6 (0.4) | −1.2 | −1.8 |
| NCAAB | up 1–3 | 1,361 | 95.0 | 94.4 | 94.0 | −0.3 (0.9) | −0.9 | −0.6 |
| NCAAB | up 3+ | 92 | 92.2 | 93.8 | 93.5 | −0.3 (3.2) | +1.3 | +1.6 |
| NHL | down 3+ | 17 | 93.9 | 88.8 | 94.1 | +5.3 (3.5) | +0.2 | −5.1 |
| NHL | down 1–3 | 191 | 93.2 | 90.2 | 87.4 | −2.8 (2.3) | −5.8 | −3.0 |
| NHL | flat | 315 | 93.0 | 91.5 | 92.4 | +0.8 (1.6) | −0.6 | −1.5 |
| NHL | up 1–3 | 53 | 91.9 | 91.7 | 88.7 | −3.0 (3.3) | −3.2 | −0.2 |

No bucket with 300 or more legs is as much as 2 standard errors from the close; the largest are 1.5 (NCAAB down 1–3 and NCAAB flat, with opposite signs). The one large miss (NBA, up 3+ pp, −7.0) has 68 legs and z = −1.6; I record it as a watch item, not a finding. This repeats the one-for-one pass-through measured in CLA-113 [R] on the 90%+ subset.

A leg whose mid has fallen 3 pp or more since first quote is no longer a 90% leg: its close averages 86.5–86.8% and it hits 85%. Any list built on the first quote has to be re-priced at placement. That is what the 5-minute quote-freshness check is for (`engine/quote_freshness.py:8`; CLA-096 recorded it as a paper review gate, and I did not re-check its status).

**Test B: pooled record against pooled closing-line value [M].**

| Sport | Legs | Dates | Record vs entry pp | SD per leg | SE by date | Closing-line value pp | SD per leg | SE by date | Variance ratio |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 3,731 | 17 | −1.5 | 26.9 | 0.44 | −1.5 | 1.7 | 0.13 | 11 |
| NCAAB | 5,745 | 19 | −2.0 | 25.2 | 0.41 | −1.9 | 1.7 | 0.08 | 26 |
| NHL | 576 | 14 | −2.6 | 29.4 | 1.20 | −2.0 | 1.3 | 0.12 | 100 |

Buying a 90c+ leg at the first quoted ask lost 1.5 to 2.6 pp of hit rate against the price, and the closing-line value said so to within 0.1 pp in NBA and NCAAB and 0.6 pp in NHL (SE 1.2). The closing-line value figure is 3 to 10 times more precise on the same legs (variance ratio 11 to 100 [D]). In NBA terms: the record needs about 17 slates to reach the precision closing-line value has after one or two [D].

**Test C: which predicts a cell's later record?** 33 cells with 50 or more legs in each window (8,557 legs in W1, 5,525 in W2). Target: the cell's W2 record against entry. Weighted by W2 legs [M].

| Predictor of the W2 record | RMSE pp |
|---|---|
| Zero (assume the ask is right) | 2.40 |
| One constant: pooled W1 record (−1.7) | 2.09 |
| One constant: pooled W1 closing-line value (−1.8) | 2.12 |
| The cell's own W1 record | 2.36 |
| The cell's own W1 record, shrunk toward the pool (600 pseudo-legs) | 2.03 |
| The cell's own W1 closing-line value | 2.01 |
| The cell's own W2 closing-line value (known only after the close) | 1.85 |
| Binomial noise floor | 2.28 |

Correlations across cells: W1 closing-line value with W2 closing-line value 0.87; W1 record with W2 record 0.33; W1 closing-line value with W2 record 0.36.

- A cell's own record is a **worse** forecast of its future record than one pooled constant (2.36 against 2.09).
- A cell's closing-line value is stable across windows (r = 0.87) and forecasts at least as well as the constant (2.01).
- Every predictor is already below the noise floor, so differences of 0.1 pp between them are not significant. The robust statements are the first bullet and the pooled equality in Test B.

**Verdict.** Row 14's claim is rejected for our sample sizes: the record told us less than the close did. **Promote closing-line-value-first grading to shadow** in the post-mortem audit (section 8.1). This is an audit metric. It does not select legs and it does not raise hit rate by itself; what it does is stop the audit from reacting to noise in class records, which Test A of 4.2 shows is most of what class records contain.

Row 108's experience, positive closing-line value that costs consume, matches ours: at 0.90+ the ask overstates the hit rate by about half the spread and the mid is calibrated [R, CLA-097, CLA-103].

### 4.4 Dabble 16-leg slips

No thread in the 120 concerns pick'em slips. I applied the agreement gate of 4.1 to graded Dabble legs that carry both a market anchor (sportsbook or Dabble no-vig price) and the raw model probability, threshold 0.70 [M].

| Cell | Legs | Dates | Hit % | Anchor % | Model % | Brier, anchor | Brier, model |
|---|---|---|---|---|---|---|---|
| Both ≥ 0.70 | 89 | 12 | 83.1 | 81.1 | 81.9 | 0.1361 | 0.1406 |
| Model only | 32 | 10 | 56.3 | 65.2 | 73.7 | 0.2571 | 0.2834 |
| Anchor only | 3 | 3 | 33.3 | 70.5 | 68.3 | too few | |
| Neither | 327 | 17 | 62.1 | 58.4 | 60.8 | 0.2318 | 0.2352 |

Selecting on the model alone (121 legs) gives 76.0% against a claimed 79.7%; selecting on the anchor alone (92 legs) gives 81.5% against 80.8% [D]. Every leg in the first two rows is dated Dec 10 or earlier, so there is no second window. The direction matches 4.1 and the earlier Dabble results [R, CLA-088, CLA-111, CLA-195]. The Dabble selector has ranked on the market anchor since v2.1 [R, CLA-096], so nothing changes. Slips stay at exactly 16 legs.

---

## 5. Class tables requested by the brief

Unique placed legs asked at 0.90 or higher, through Dec 25 [M]. The gap is hit rate minus ask; z uses the game-clustered error.

| Class | Legs | Dates | Games | Hit % | Ask % | Gap pp | SE by game | z |
|---|---|---|---|---|---|---|---|---|
| All 90c+ | 2,998 | 40 | 514 | 92.3 | 93.0 | −0.64 | 0.55 | −1.2 |
| Protected YES floors (`*PROT`) | 264 | 5 | 37 | 87.5 | 93.3 | −5.75 | 2.33 | −2.5 |
| Standard YES props | 660 | 33 | 181 | 92.4 | 92.8 | −0.41 | 1.07 | −0.4 |
| NO props (ceilings) | 1,607 | 24 | 214 | 93.3 | 93.1 | +0.18 | 0.71 | +0.3 |
| Totals, non-NCAAB (boosters) | 146 | 18 | 99 | 93.8 | 92.6 | +1.27 | 2.11 | +0.6 |
| All game lines, non-NCAAB | 195 | 20 | 110 | 92.8 | 92.5 | +0.32 | 2.02 | +0.2 |
| NCAAB lines | 272 | 12 | 153 | 90.8 | 92.6 | −1.75 | 1.83 | −1.0 |
| Asked 97c+ | 265 | 21 | 101 | 96.2 | 97.7 | −1.44 | 1.25 | −1.2 |

**Protected floors, matched dates [M].** YES props asked 0.90+:

| Group | Legs | Dates | Games | Hit % | Ask % | Gap pp (SE by game) | 90–95c: legs, hit / ask | 95c+: legs, hit / ask |
|---|---|---|---|---|---|---|---|---|
| `*PROT` YES | 264 | 5 | 37 | 87.5 | 93.3 | −5.8 (2.3) | 198, 83.8 / 92.1 | 66, 98.5 / 96.7 |
| Standard YES, same 5 dates | 42 | 5 | 18 | 90.5 | 92.7 | −2.2 (4.8) | 32, 87.5 / 91.7 | 10, 100 / 95.7 |
| Standard YES, other December dates | 261 | 9 | 64 | 90.4 | 91.9 | −1.4 (1.8) | 252, 90.1 / 91.7 | 9, 100 / 95.1 |
| Standard YES, before December | 357 | 19 | 99 | 94.1 | 93.6 | +0.6 (1.4) | 235, 93.6 / 92.2 | 122, 95.1 / 96.2 |

The protected shortfall is real in size but rests on five dates (Nov 27, Dec 21–25) and sits entirely in the 90–95c band; protected legs at 95c+ went 65 of 66. Standard YES props on the same dates were also weak, on 42 legs. This is the pattern earlier briefs reported [R, CLA-116, CLA-178]. **No thread in the 120 addresses protected floors, and nothing here changes the rule that `*PROT` is mandatory on every YES player prop.**

**NO ceilings and boosters.** NO props are the best-calibrated class against the ask (+0.18 on 1,607 legs). Non-NCAAB totals ran +1.3 on 146 legs, inside one standard error. NCAAB totals remain the weak booster cell: 113 of 133 placed legs (85.0%) against roughly 92c [D from the count table; R, CLA-177]. No thread in the 120 offers a tested feature for either class beyond the price.

---

## 6. Ledger of the 120 rows

Full machine-readable version: `CLA-202_scripts/labels.psv`. Rank and thread id are given as `rank:id`.

**RULE (10) — lessons our data confirms, already in force**

| Row | Thread content [C] | Where confirmed |
|---|---|---|
| 1:1r21vru | NFL totals ensemble; extreme confidence under-performs; leak found by a commenter | Model cap and price anchor [R, CLA-096 R-17, CLA-184]; agreement gate 4.1 |
| 3:1ubletl | Ten Polymarket strategies, none clears a bootstrap interval after about 2% cost | Mid is unbiased on longshots [R, CLA-195] |
| 8:1upss5h | About 1,000 configurations over 34 markets fail out of sample | Price anchor [R, CLA-096 M-3] |
| 12:1yf7jy5 | 15 million odds comparisons, no validated edge | Same |
| 22:1l0r0vs | Two-year build; a testing bug explained the results | Leakage checklist [R, CLA-096 M-1] |
| 23:1i65n8a | NFL modelling notes: predict the close | Price anchor |
| 27:1ymk169 | Self-hosted +EV system closed after 8 weeks; Kalshi prop edges last about 10 minutes | Freshness guard [R, CLA-096 S5, CLA-114] |
| 38:1hw38vo | Prop-system lessons: optimise log loss, replay by date | Walk-forward rules in force |
| 42:1ylswcs | Kalshi NBA and college research: what failed | NCAAB price cap [R, CLA-096 R-34, CLA-181] |
| 103:1yri958 | Closing-line questions: prop closes, segment noise | Two-week blocks, game-day clustering [R, CLA-096 M-6]; 4.3 |

**LEAD (1)**: 10:1yja7zz, umpire metric. Outcome-level index in shadow for 2027 [R, CLA-096]; pitch-level tendency rejected [R, CLA-170].

**NULL (14) — tested on our data, no gain**

| Row | Claim [C] | Test |
|---|---|---|
| 6:1rsftm6 | NBA props: rolling windows, positional defence, drop rest, scrub Cup games | [R, CLA-096 2.5–2.7; CLA-200] |
| 17:1u45t5a | MLB win model: bullpen fatigue, wind direction | Totals tails null once the close is known [R, CLA-121]; wind [R, CLA-167] |
| 28:1hhc0x2 | Last-five-game averages as projections | Plain windows lose to season frequency [R, CLA-096 2.7, CLA-193] |
| 32:1w0d9kh | Bullpen-innings record, live | [R, CLA-096 R-03, CLA-168] |
| 48:1qj8l2c | NFL overtime: receiving first wins | No change in overtime totals [R, CLA-096 2.4] |
| 49:1bbefyw | NBA referee anecdote | Crew indices null [R, CLA-148, CLA-200] |
| 56:1yoy7r6 | 13,540 lines, Kalshi against sportsbooks | 3 pp book-edge rule rejected [R, CLA-195] |
| 61:1m8z91, 86:12t6lj | One NFL game says little; streaks add nothing | [R, CLA-096 R-24, R-25] |
| 65:1px1qnv | Points created by assists | Potential-assist twin null [R, CLA-140] |
| 74:1qft4sg | NBA game environment and variance | Garbage-time features null pre-game [R, CLA-117] |
| 94:1vped59 | Hot hand | Streak feature null against asks [R, CLA-125] |
| 97:1pqwuqj | Learn the book's same-game factor `P(parlay) / (P(A) P(B))` from scraped two-leg prices | Correlation overlay does not beat the product of asks for hit probability [R, CLA-104]; the pricing curve itself is fitted in CLA-175/177 |
| 109:1r1k8e6 | Props tool: L5/L10/L20 hit rates | Traffic lights rejected [R, CLA-193] |

**NEW (6) — first tested here**: 5:1tc3o7h (4.2) · 14:1r2hqhh, 39:1yil9sj, 69:1yio09t, 95:1yrg6bw, 108:1yndpk0 (4.3).

**NODATA (11) — maps to a leg in principle, data not on disk**

| Row | Content | What is missing |
|---|---|---|
| 7:1u2j070 | Stack of nine home-run signals | No home-run legs with prices; MLB off season |
| 9:1sf6qac, 20:1qq15wf, 29:1jkdlwp, 87:1u990dp | MLB pitcher suppression ranking, player Elo, deception score, bullpen construction index | Pitch-level history (one day on disk); no 2027 legs yet |
| 18:1ukyjqa | College player impact metric | Stint data with as-of dates |
| 57:1tj8f7v | "Luck" model from expected-minus-actual gaps | Season Statcast; the NBA analogue (recency lights) is null [R, CLA-189, CLA-193] |
| 70:1s26jte | Catcher framing in strikeout probability | Pitch-level called strikes; confirmed lineups with times |
| 76:1p1igj2 | Per-touch NBA metric | Touch tracking; drive and paint-touch twin null [R, CLA-143] |
| 43:1wgx5w8, 90:1t2rlc9 | Polymarket wallet studies | No wallet data [R, CLA-195] |

**NOLEG (59)**: tools, data packages, apps, descriptive stats, season projections, single-game picks, questions. Ranks 11, 24–26, 30, 33–37, 44–47, 50–55, 58–60, 63, 64, 67, 68, 71–73, 75, 77, 79–85, 88, 92, 93, 99–102, 104–107, 110–115, 117–119.

**EXCL (19)**: soccer, tennis, table tennis, KBO, World Cup, college baseball, a Bitcoin market. Ranks 2, 4, 13, 15, 16, 19, 21, 31, 40, 41, 62, 66, 78, 89, 91, 96, 98, 116, 120. None of their numbers is used.

---

## 7. Effect on the six priorities

| Priority | What the 120 threads add | Evidence |
|---|---|---|
| Protected star floors | Nothing. No thread addresses them | Section 5: shortfall confined to 90–95c on five dates |
| Right-tail breakouts (NO ceilings) | Nothing beyond the price. NO props are calibrated to the ask | 1,607 legs, +0.18 pp |
| Independent tail-total and spread boosters | Nothing new. NCAAB totals remain the weak cell | 133 legs at 85.0% |
| Dabble 16-leg accuracy | Nothing new; the anchor rule already governs selection | 4.4 |
| Combo multiplier efficiency | Row 97's learned factor is the pricing curve already fitted in CLA-175/177. New here: a missed leg sits on 1.91 tickets, a hit leg on 1.71 | 4.2 Test B |
| Pre-bet and post-mortem auditing | **Two usable practices**: closing-line-value-first grading; unique-leg, game-clustered statistics | 4.2, 4.3; specs in 8 |

---

## 8. Specifications (shadow only; nothing here places, sizes or blocks a bet)

### 8.1 Closing-line-value-first audit record

Feature definitions, per unique leg on a placed or shadow ticket:

| Field | Definition |
|---|---|
| `entry_ask`, `entry_mid` | Ask and (bid + ask) / 2 at the quote used for placement |
| `close_mid` | Last (bid + ask) / 2 recorded before the scheduled start; null if that quote is more than 60 minutes before start |
| `clv_pp` | 100 × (`close_mid` − `entry_ask`) |
| `move_pp` | 100 × (`close_mid` − `entry_mid`) |
| `move_bucket` | `down3` ≤ −3 · `down1` (−3, −1] · `flat` (−1, +1) · `up1` [+1, +3) · `up3` ≥ +3 |
| `agree_cell` | `both`, `model_only`, `mid_only`, `neither` at threshold 0.90 on `cal_p` and `entry_mid` |
| `cell` | sport × market × side × entry-ask band (85–89, 90–94, 95+) |
| `copies` | Number of tickets on the slate that carry this leg |

Cell summary per trailing window (14 slates):

- `rec_gap_pp` = 100 × mean(hit − `entry_ask`) on unique legs, with `rec_se_pp` clustered by game.
- `clv_mean_pp` = mean `clv_pp`, with `clv_se_pp` clustered by date.
- `rec_minus_clv_pp` and its z, using sqrt(`rec_se_pp`² + `clv_se_pp`²).
- Flags: `CLV_NEGATIVE` if `clv_mean_pp` < −2.5 and unique legs ≥ 100 (the pooled level here was −1.5 to −2.0, the half-spread). `CLOSE_SUSPECT` if |z of `rec_minus_clv_pp`| ≥ 3 and unique legs ≥ 600. `RECORD_ONLY` (informational) when the record deviates and closing-line value does not: no action.

### 8.2 Evidence gate for any class-level claim

A claim that a class of legs hits more or less often than its price is accepted as evidence only if all hold:

1. Computed on unique legs (key: market ticker, side, date), not ticket-leg rows.
2. Error clustered by game; if fewer than 10 clusters, report "not estimable".
3. Reference is the mid where one exists, otherwise the ask with the half-spread stated.
4. Sample size: with 27 pp per-leg spread and the 1.31 game-clustering factor measured in 4.2, a 2 pp effect at z ≥ 2.5 needs about 1,500 unique legs; a 1 pp effect needs about 6,000 [D: (27 / 0.8)² × 1.31 = 1,492; (27 / 0.4)² × 1.31 = 5,969].
5. Same sign in two disjoint chronological windows.
6. Stated in advance of the test window.

### 8.3 Thread triage score (optional tooling)

Hard filter first: drop a thread whose title or text matches `soccer|tennis|ufc|mma|world cup|liga pro|kbo|1x2|european football|premier league`, or whose subreddit is not sport, betting or prediction-market related. Then:

| Points | Condition (lower-cased title + text unless noted) |
|---|---|
| +3 | Sport tag is one of nba, nfl, nhl, mlb, ncaab, ncaaf, betting |
| +2 | A stated sample: `[0-9][0-9,]{2,}` followed by picks, bets, games, matches, legs, props, pitches, signals or lines; or `n = NN` |
| +2 | `closing line`, `clv`, `pinnacle`, `brier`, `log loss`, `calibrat`, `breakeven`, `vig` |
| +2 | `walk forward`, `out of sample`, `holdout`, `oos`, `backtest`, `leak` |
| +1 | `prop`, `parlay`, `over under`, `total`, `spread`, `strikeout`, `rebound`, `assists`, `kalshi` |
| −3 | Title contains app, site, tool, extension, package, release, database, toolbox, scrap, dashboard, feedback, testers, simulator, repo |

Send to a research brief only threads scoring 5 or more that state a claim; index the rest.

### 8.4 Prototype (Python, **not executed** — the runner refuses Python)

```python
# cla202_audit_proto.py -- reads JSONL only; opens no database; places nothing.
import json, math, re, collections

def band(a):
    return "85-89" if a < 0.90 else "90-94" if a < 0.95 else "95+"

def move_bucket(mv_pp):
    if mv_pp <= -3: return "down3"
    if mv_pp <= -1: return "down1"
    if mv_pp < 1:   return "flat"
    if mv_pp < 3:   return "up1"
    return "up3"

def agree_cell(cal_p, mid, t=0.90):
    if cal_p is None or mid is None: return None
    if cal_p >= t and mid >= t: return "both"
    if cal_p >= t: return "model_only"
    if mid >= t:   return "mid_only"
    return "neither"

def leg_record(leg):
    # leg: dict with sport, market, side, date, game, entry_ask, entry_bid,
    # close_ask, close_bid, close_age_min, cal_p, hit, is_prot, stake_usd, copies
    em = (leg["entry_ask"] + leg["entry_bid"]) / 2
    cm = None
    if leg.get("close_bid") is not None and leg.get("close_age_min", 1e9) <= 60:
        cm = (leg["close_ask"] + leg["close_bid"]) / 2
    out = dict(leg)
    out.update(
        schema="cla202.clv_audit.v1", entry_mid=em, close_mid=cm,
        clv_pp=None if cm is None else 100 * (cm - leg["entry_ask"]),
        move_bucket=None if cm is None else move_bucket(100 * (cm - em)),
        agree_cell=agree_cell(leg.get("cal_p"), em),
        cell="/".join([leg["sport"], leg["market"], leg["side"], band(leg["entry_ask"])]),
    )
    return out

def cluster_se(rows, key, val):
    # rows: list of dicts; SE of the mean of val(row), clustered on key(row)
    groups = collections.defaultdict(lambda: [0, 0.0])
    for r in rows:
        g = groups[key(r)]; g[0] += 1; g[1] += val(r)
    n = sum(g[0] for g in groups.values()); d = len(groups)
    if d < 10: return None                      # not estimable
    mu = sum(g[1] for g in groups.values()) / n
    ss = sum((g[1] - g[0] * mu) ** 2 for g in groups.values())
    return math.sqrt(ss * d / (d - 1)) / n

def cell_summary(recs, window):
    uniq = {}
    for r in recs:                               # unique legs only
        uniq.setdefault((r["ticker"], r["side"], r["date"]), r)
    rows = [r for r in uniq.values() if r["hit"] is not None]
    n = len(rows)
    if n == 0: return None
    rec = 100 * sum(r["hit"] - r["entry_ask"] for r in rows) / n
    rec_se = cluster_se(rows, lambda r: r["game"], lambda r: 100 * (r["hit"] - r["entry_ask"]))
    cl = [r for r in rows if r["clv_pp"] is not None]
    clv = sum(r["clv_pp"] for r in cl) / len(cl) if cl else None
    clv_se = cluster_se(cl, lambda r: r["date"], lambda r: r["clv_pp"]) if cl else None
    z = None
    if clv is not None and rec_se and clv_se:
        z = (rec - clv) / math.sqrt(rec_se ** 2 + clv_se ** 2)
    flag = "OK"
    if clv is not None and clv < -2.5 and n >= 100: flag = "CLV_NEGATIVE"
    if z is not None and abs(z) >= 3 and n >= 600:  flag = "CLOSE_SUSPECT"
    return dict(schema="cla202.cell_summary.v1", window=window, cell=rows[0]["cell"],
                n_unique=n, n_rows=len(recs), n_games=len({r["game"] for r in rows}),
                n_dates=len({r["date"] for r in rows}),
                rec_gap_pp=rec, rec_se_game_pp=rec_se, clv_mean_pp=clv,
                clv_se_date_pp=clv_se, z_rec_minus_clv=z, flag=flag)

EXCL = re.compile(r"soccer|tennis|\bufc\b|\bmma\b|world cup|liga pro|\bkbo\b|1x2|european football|premier league")
def triage_score(title, text, sport_tag):
    t = (title + " " + (text or "")).lower(); ti = title.lower()
    if EXCL.search(t): return None               # hard scope filter
    s = 3 if re.match(r"(nba|nfl|nhl|mlb|ncaab|ncaaf|betting)", sport_tag or "") else 0
    s += 2 if re.search(r"[0-9][0-9,]{2,} ?\+? ?(picks|bets|games|matches|legs|props|pitches|signals|lines)|n ?= ?[0-9]{2,}", t) else 0
    s += 2 if re.search(r"closing line|\bclv\b|pinnacle|brier|log.?loss|calibrat|breakeven|\bvig\b", t) else 0
    s += 2 if re.search(r"walk.forward|out.of.sample|holdout|\boos\b|backtest|leak", t) else 0
    s += 1 if re.search(r"\bprops?\b|parlay|over.?under|\btotals?\b|\bspread|strikeout|rebound|assists|kalshi", t) else 0
    s -= 3 if re.search(r"\bapp\b|\bsite\b|\btool\b|extension|package|release|database|toolbox|scrap|dashboard|feedback|testers|simulator|repo\b", ti) else 0
    return s
```

### 8.5 Shadow-output schema

One JSON object per line. Stakes are in dollars.

```json
{"schema":"cla202.clv_audit.v1","slate_date":"2026-12-27","ticker":"KXNBAREB-...","side":"no",
 "sport":"nba","market":"player_rebounds","is_prot":false,"game":"26DEC27XXXYYY",
 "ticket_ids":["..."],"copies":2,"stake_usd":3.25,
 "entry_ts":"2026-12-27T15:02:11-08:00","entry_ask":0.93,"entry_mid":0.92,"cal_p":0.935,
 "close_ts":"2026-12-27T16:28:40-08:00","close_mid":0.915,"close_age_min":1.3,
 "clv_pp":-1.5,"move_bucket":"flat","agree_cell":"both","cell":"nba/player_rebounds/no/90-94",
 "hit":null}
{"schema":"cla202.cell_summary.v1","window":"2026-12-27..2027-01-09","cell":"nba/player_rebounds/no/90-94",
 "n_unique":0,"n_rows":0,"n_games":0,"n_dates":0,"rec_gap_pp":null,"rec_se_game_pp":null,
 "clv_mean_pp":null,"clv_se_date_pp":null,"z_rec_minus_clv":null,"flag":"OK"}
```

Suggested path: `research/claude_architect/shadow/cla202_clv_audit_<date>.jsonl`. The example values are placeholders, not data.

---

## 9. Promotion and demotion criteria

These were written after the tables in section 4, so they are not pre-registered against that data. They apply to dates from Dec 27 2026.

**Closing-line-value-first grading: shadow → standard post-mortem section.** All of, over the next 14 slates and at least 2,000 unique tracked legs asked 0.90+:

1. Pooled |record − closing-line value| ≤ 1.0 pp in NBA and in NHL separately (it was 0.0 and 0.6 here).
2. Every move bucket with 300 or more legs has hit rate within 2 game-clustered standard errors of the closing mid.
3. The date-clustered error of mean closing-line value is at most half that of the mean record (here 0.13 against 0.44 in NBA).
4. Coverage: `close_mid` present for at least 90% of placed legs.

Demote if criterion 1 fails in two consecutive 7-slate windows, or coverage falls below 75%.

**Evidence gate (8.2): adopt now** as a reporting convention. It changes no code path.

**Agreement gate and track-record confidence gate: rejected.** Reopen the agreement gate only if a second estimator that is not anchored to the Kalshi price becomes available (for example a sharp-book consensus with timestamps) and it beats the mid on Brier in two windows of 1,500 or more unique legs.

**Triage score: shadow.** Promote if, on the next harvest of at least 100 newly labelled threads (labels by someone who has not seen the score), its top 40 holds at least 5 more leg-mappable threads than the catalog score's top 40.

**Any leg-selection rule from this table: none proposed.**

---

## 10. Not verified, and caveats

- **No Python.** Every number tagged [M] comes from an inline `jq` program listed in `CLA-202_scripts/README.md`. The code in 8.4 has never run.
- **Thread labels are judgment.** A second reader would move some rows between NULL, NODATA and NOLEG. The 19 excluded rows and the 36 tool rows are unambiguous. Sixty threads have no captured comments, so a rebuttal in the comments (as happened to row 1) would be invisible.
- **Sport coverage.** Tracked panels: NBA props, NCAAB lines, NHL points, Dec 3–25. Nothing here tests NFL, NCAAF or MLB legs directly.
- **Closing-line value is against Kalshi's own close.** A sportsbook close might behave differently; the one comparison on disk found the Kalshi mid at least as accurate as the DraftKings close on NCAAB lines [R, CLA-195].
- **First quote is not our placement time.** Section 4.3 enters at the first recorded quote, which can be many hours before the game. Placed-leg closing-line value was not computed; the existing post-mortem figure is biased [R, CLA-098].
- **Overlapping folds.** The 96 cell-folds in 4.2 share training data; the standard errors treat them as clusters, which is optimistic.
- **Cluster errors with few clusters.** The protected-floor date error (5 dates) and the NCAAB-line date error (12 dates) came out below the independent error; I used the game-clustered figure instead.
- **Dec 26 holdout is one date** with no NCAAB.
- **Sibling results.** I relied on the CLA-200 summary note for CLA-199's verdict and did not read either report in full. CLA-201 finished while this report was being written; its summary note gives the same protected-floor figures from its own pass (264 legs, 87.5% against a 93.25c ask, error 0.76 by date and 2.33 by game), which is an independent check on section 5. CLA-203 and 204 were queued.
- **Web.** No web request was made; thread content is the harvested text only.

---

## 11. Files and reproduction

| File | Content |
|---|---|
| `research/claude_architect/reports/CLA-202_scripts/labels.psv` | 120 lines: rank, thread id, scope, type, outcome, briefs |
| `research/claude_architect/reports/CLA-202_scripts/labels.jsonl` | Same as JSON lines |
| `research/claude_architect/reports/CLA-202_scripts/README.md` | The `jq` programs for sections 3–5 with check values |

No production file, database, daemon or git state was touched. No bet, RFQ or order was created.
