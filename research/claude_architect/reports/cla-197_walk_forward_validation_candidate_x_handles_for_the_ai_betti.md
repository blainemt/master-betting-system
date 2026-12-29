# CLA-197 — Walk-forward validation: candidate X handles for the "AI & Betting Alpha" list

Claude Architect, Worker 6. Written 2026-12-27 (session start 02:03 PT). Research only: no bets, no RFQs, no database opened, no production file edited, nothing committed.

## 1. Verdict

**Reject as a leg-accuracy input. Keep as list hygiene only, with a claims gate. One NHL shadow flag comes out of the work and is not promotable yet.**

- The topic is a three-line list of accounts to follow (`research/discovery/external_models_gap_audit_2026-12-23.md:59-62`), not a model idea. It names two verified handles (@MoneyPuckdotcom, @EvolvingHockey) and six brands whose handles the scout did not verify (Unabated, Dunks & Threes, Outlier, Props.cash, Dimers, Pikkit).
- Following an account cannot change a leg's hit rate by itself. What can be tested is (a) what the X scout has produced so far, in date order, and (b) whether the numbers these accounts publish improve 90%+ legs. Both were tested on files on disk.
- **The X scout has produced no betting edge.** Of 36 graded specs that came from the X scout and the external-model audit, 0 were graded as an edge, 23 as no edge, 3 inconclusive, 7 as harness or cost-accounting fixes, and 3 I could not classify from the first verdict line. The 95% upper bound on the edge rate is 8%.
- **@MoneyPuckdotcom is already being scanned and has yielded nothing.** Four of its posts were logged on Dec 24–26 (standings, a defensive-pair leaderboard, a link, one with no stored text). None was marked a post of interest, none carries a pre-game probability for a named game.
- **MoneyPuck's actual data does not improve 90c+ NHL legs.** Seven leak-free features (five from the prior-season MoneyPuck skater file, two as-of twins of team xG against and goalie GSAx) were added to the Kalshi mid by walk-forward refits on 2,136 graded NHL points legs. The best Brier change on 90c+ legs is −0.00005 ± 0.00005 against a base of 0.068; three features made it worse.
- **The other handles' content was already null and stays null.** Last-5 and last-10 hit-rate lights (Outlier, Props.cash) change Brier on NBA 90%+ floors by −0.00005 ± 0.00010 and on NO ceilings by 0.00000 ± 0.00005. Team-total anchoring (Dimers) makes 90%+ points floors worse by +0.00077 ± 0.00042.
- **One cell is worth watching in shadow.** NO points legs at 90c+ on skaters whose prior-season individual expected goals were below 0.591 per 60 minutes went 138 of 142 (97.2%) against a 93.3c ask on dates after the cut was set, including a Dec 26 holdout I graded from box scores (27 of 27). Other NO points legs went 263 of 288 (91.3%) against 92.3c. This was found after looking at 21 cells, so it is a shadow flag with pre-registered criteria (section 9), not a rule.

Nothing in this report changes a stake, a gate or a ticket. Dollar exposure change: $0.

## 2. What the brief's topic is

The brief title is a section heading of the gap audit that the auto-replenisher turned into a brief. The whole section reads:

> - @MoneyPuckdotcom (NHL xG/GSAx/starting-goalie model)
> - @EvolvingHockey (NHL xG, GAR/RAPM, deployment)
> - Unabated, Dunks & Threes, Outlier, Props.cash, Dimers, Pikkit official handles were not verified in this pass — verify before adding.

It holds no hypothesis, threshold or claim. I read it as two questions that files on disk can answer:

1. **Process:** does adding accounts to the tracked list produce ideas that improve leg accuracy? Tested on the X scout's own logs in date order (section 4).
2. **Content:** does what each account publishes improve realized hit rate or calibration of 90%+ legs, NO ceilings and tail-total boosters? Tested on graded Kalshi legs with the account's real data where it is on disk (MoneyPuck) and with as-of twins elsewhere (sections 6 and 7).

Handle verification itself needs X or the web. This brief is limited to files on disk, so the six unverified handles remain unverified and I do not guess their spellings.

## 3. Data and method

| Source | Rows | Used for |
|---|---|---|
| `research/discovery/x_research/seen_posts.json` | 2,038 posts, 1,107 authors, six scan dates (Dec 16, 17, 23, 24, 25, 26) | Post funnel |
| `research/discovery/x_research/tracked_authors.json` | 47 authors, 73 posts of interest | Author cohorts |
| `research/freebuff_runs/MASTER_FINDINGS.md` | 36 X-sourced or audit-sourced spec verdicts | Spec outcomes |
| `research/freebuff_runs/ext007_work/cache/moneypuck_skaters_2025.csv`, `…_2026.csv` | 940 and 833 skaters | Real MoneyPuck features |
| `CLA-120_scripts/kl.jsonl` + `CLA-157_scripts/kl157.jsonl` | 2,136 graded Kalshi NHL points legs, Dec 3–21, 14 dates | NHL leg test |
| `research/forward_tracker/log.jsonl` + `data/raw/nhl_box/*.json` | 299 pre-game legs, 280 graded, Dec 26 | NHL holdout |
| `CLA-189_scripts/legs_feat.jsonl` | 13,215 Kalshi NBA legs, Dec 3–25 | NBA leg test |
| `CLA-189_scripts/goalie_wf.jsonl` | 3,760 NHL team-games, 2025-26 and 2026-27 | Starter prior vs totals |

**Walk-forward design for leg tests.** Dates are sorted. For each test date, two models are refit on every earlier date only:

- model A: `logit(p) = logit(mid) + a`
- model F: `logit(p) = logit(mid) + a + b·z`, where `z` is the feature standardized on the training rows

The feature's value is `Brier(F) − Brier(A)` on the test date, so a general shift in calibration is not credited to the feature. Negative is better. Standard errors cluster by date. The baseline is the last pre-game Kalshi mid on quotes narrower than 5 cents (wider quotes overstate hit rates; CLA-125).

**Feature orientation.** Every feature is signed toward the leg hitting. 98% of the NHL legs at 90c+ are NO legs, so a "high" player feature means a less productive skater.

**Leak control.** The 2025 MoneyPuck file is the finished 2025-26 season, so it is strictly prior to every 2026-27 leg. The 2026 file is a Dec 24 snapshot that already contains the test games; it is scored separately and labeled leaky.

**Tools.** Python and DuckDB are refused in this runner, so every number comes from inline `jq`. Programs and extracts are in `research/claude_architect/reports/CLA-197_scripts/`. The prototype Python there was not executed.

## 4. Process test: what the X scout has produced, in date order

### 4.1 Post funnel by scan date

| Scan date | Posts logged | Marked reviewed | By currently tracked authors | Posts of interest |
|---|---|---|---|---|
| Dec 16 | 671 | 21 | 106 | 30 |
| Dec 17 | 104 | 9 | 29 | 3 |
| Dec 23 | 232 | 15 | 107 | 14 |
| Dec 24 | 436 | 31 | 61 | 15 |
| Dec 25 | 303 | 23 | 47 | 6 |
| Dec 26 | 292 | 107 | 44 | 5 |
| **All** | **2,038** | **206** | **394** | **73** |

3.6% of logged posts became a post of interest. The rate fell from 4.5% on the first pass to 1.7% on Dec 26.

### 4.2 Do tracked authors keep producing after they are added?

This is the walk-forward form of "add this handle": pick authors on one date, count what they yield on later dates. Twenty authors have no add date in the file; I set the first 14 to the file's creation date (Dec 16) and the other six to the date of their first post of interest (Dec 23).

| Added | Authors | Posts of interest at add | Later posts logged | Authors with a later post | Later posts of interest | Authors with a later post of interest |
|---|---|---|---|---|---|---|
| Dec 16 | 20 | 30 | 133 | 12 | 7 | 4 |
| Dec 17 | 3 | 3 | 1 | 1 | 0 | 0 |
| Dec 23 | 6 | 7 | 2 | 1 | 0 | 0 |
| Dec 24 | 7 | 15 | 46 | 6 | 0 | 0 |
| Dec 25 | 6 | 6 | 10 | 3 | 0 | 0 |
| Dec 26 | 5 | 5 | 0 | 0 | 0 | 0 |

- The first cohort (23 authors, Dec 16–17) had 134 later posts logged; 7 became posts of interest (5.2%), from 4 authors (@jasperbellx 4, and one each from three others). Nineteen of 23 authors produced nothing further.
- The 24 authors added since Dec 23 have 58 later posts and no later post of interest. Their window is one to three days.
- If all 20 undated authors are treated as added on Dec 16, the first-cohort count rises to 14 later posts of interest from 10 of 29 authors. That is the upper bound.

An author is usually added because of one post. Most do not repeat.

### 4.3 What the specs became

`MASTER_FINDINGS.md` holds a verdict for 36 specs from this pipeline (34 numbered `XRES`, one `XRES-LIVE`, one `EXT`).

| Verdict (first verdict line) | Count | Items |
|---|---|---|
| Betting edge | 0 | — |
| No edge | 23 | XRES-006, 008, 009, 012, 013, 014, 015, 017, 018, 019, 021, 023, 026, 027, 028, 029, 032, 035, 036, 037, 038, 039; EXT-006 |
| Inconclusive | 3 | XRES-016, 020, 025 |
| Harness or process adopted, no edge claim | 5 | XRES-004, 011, 031, 033, XRES-LIVE (stick-or-switch gate) |
| Calibration or cost fix, no executable edge | 2 | XRES-022, 030 |
| Not classified from the first line | 3 | XRES-007, 010, 024 |

With 0 edges in 36, the one-sided 95% upper bound on the edge rate is 8.0%. The useful output of the X scout has been evaluation discipline (sealed harness, noise floor, sequential gate), not leg probabilities. At least three more specs are queued and ungraded.

## 5. What the candidate handles have actually posted

| Handle | Posts in the log | Posts of interest | Specs | Gradable pre-game probabilities |
|---|---|---|---|---|
| @MoneyPuckdotcom | 4 (Dec 24: 2, Dec 25: 1, Dec 26: 1) | 0 | 0 | 0 |
| @EvolvingHockey | 0 | 0 | 0 | 0 |
| Unabated, Dunks & Threes, Outlier, Props.cash, Dimers, Pikkit | 0 under any matching username | 0 | 0 | 0 |

The four MoneyPuck posts:

| Scan date | Likes | Bookmarks | Stored text |
|---|---|---|---|
| Dec 24 | 580 | 41 | "Defensive pairings with lowest goals against. (Minimum 250 minutes played together 5 on 5)." |
| Dec 24 | 150 | 6 | "NHL standings" |
| Dec 25 | 32 | 8 | "Best use of AI in hockey yet" (link) |
| Dec 26 | 378 | 10 | none stored (posted 9:36 AM PT) |

- MoneyPuck's posts have been captured on three consecutive scan days, which is consistent with the account already being on the List. The log does not record List membership. The account is not in `tracked_authors.json`.
- The posts are season-level tables. The models the gap audit credits to MoneyPuck (xG, GSAx, starting-goalie probability) live on its website and in its season CSVs, which are already on disk. The X account is not how that data arrives.
- For scale, the noisiest account already scanned (@monsterdotbet, not a candidate here) has 88 logged posts in three days, 7% of all posts since Dec 23, with a median of 1 like and 0 bookmarks. It produced one live hit: five claims in `ext_sim_claims_1774195640240947200.csv`, all still pending. Product accounts cost scan volume.

## 6. Content test, NHL: MoneyPuck and Evolving-Hockey numbers on 90c+ legs

### 6.1 Panel

2,136 graded Kalshi NHL points legs (2,123 unique tickers), Dec 3–21. By side and threshold: NO 2+ 1,553, NO 1+ 287, NO 3+ 242, YES 1+ 54. Legs asked at 90c or more: 634, of which 597 have quotes narrower than 5c. The prior-season MoneyPuck join covers 1,999 legs (93.6%); the Dec 24 snapshot covers 2,121.

Test window Dec 7–21 (10 dates, first four dates are burn-in). On the 374 tight 90c+ test legs: hit 92.8%, ask 92.5c, mid 91.5c. Against the ask +0.3 ± 1.2 points; against the mid +1.3 ± 1.3. The burn-in dates ran 89.7% against a 92.5c ask.

### 6.2 Walk-forward Brier change, 90c+ legs

`Δ feature` is model F minus model A. Negative is better. Base Brier of the mid is 0.068 to 0.071 depending on join coverage.

| Feature | Source | Leak-free | n | Δ feature ± SE | Dec 7–12 | Dec 16–21 | All tight legs (n ≈ 1,270–1,340) |
|---|---|---|---|---|---|---|---|
| Opponent even-strength xG against | as-of twin (r 0.90 with Evolving-Hockey) | yes | 368 | −0.00003 ± 0.00026 | −0.00015 ± 0.00039 | +0.00023 ± 0.00011 | −0.00002 ± 0.00051 |
| Opposing starter GSAx per shot | as-of twin (r 0.91) | yes | 368 | +0.00017 ± 0.00018 | +0.00022 ± 0.00025 | +0.00006 ± 0.00006 | +0.00045 ± 0.00042 |
| Points per game | MoneyPuck 2025-26 | yes | 342 | −0.00005 ± 0.00005 | −0.00003 ± 0.00006 | −0.00010 ± 0.00011 | +0.00004 ± 0.00015 |
| Individual xG per 60 | MoneyPuck 2025-26 | yes | 342 | +0.00012 ± 0.00006 | +0.00016 ± 0.00009 | +0.00004 ± 0.00003 | +0.00013 ± 0.00006 |
| Goals minus xG per game | MoneyPuck 2025-26 | yes | 342 | +0.00015 ± 0.00009 | +0.00021 ± 0.00012 | +0.00002 ± 0.00007 | +0.00037 ± 0.00021 |
| Game score per game | MoneyPuck 2025-26 | yes | 342 | −0.00003 ± 0.00007 | −0.00003 ± 0.00009 | −0.00004 ± 0.00014 | +0.00011 ± 0.00026 |
| On-ice xG share, 5-on-5 | MoneyPuck 2025-26 | yes | 342 | −0.00004 ± 0.00004 | −0.00009 ± 0.00005 | +0.00009 ± 0.00004 | +0.00025 ± 0.00039 |
| Points per game | MoneyPuck Dec 24 snapshot | **no** | 372 | −0.00024 ± 0.00020 | −0.00022 ± 0.00027 | −0.00028 ± 0.00030 | −0.00024 ± 0.00075 |
| Individual xG per 60 | MoneyPuck Dec 24 snapshot | **no** | 372 | −0.00018 ± 0.00008 | −0.00015 ± 0.00009 | −0.00023 ± 0.00016 | +0.00003 ± 0.00029 |
| Goals minus xG per game | MoneyPuck Dec 24 snapshot | **no** | 372 | +0.00041 ± 0.00055 | +0.00056 ± 0.00081 | +0.00006 ± 0.00007 | +0.00011 ± 0.00077 |
| On-ice xG share, 5-on-5 | MoneyPuck Dec 24 snapshot | **no** | 372 | −0.00012 ± 0.00011 | −0.00014 ± 0.00016 | −0.00008 ± 0.00017 | +0.00006 ± 0.00057 |

Readings:

- No leak-free feature improves 90c+ legs. The best is 0.07% of base Brier and within one standard error of zero. Three are worse; individual xG per 60 is worse by two standard errors.
- The intercept alone (model A against the raw mid) is +0.00017 ± 0.00012: the early-December shortfall the refit learned did not persist.
- The leaky snapshot looks better (−0.00018 at z −2.3, −0.00024) than the same features from the clean file (+0.00012, −0.00005). A snapshot that already contains the test games manufactures a gain. Reading MoneyPuck's current-season tables off a post and backtesting them would do exactly this.
- EXT-007 (`research/freebuff_runs/ext007_*.json`) ran 52 NHL Brier tests of advanced-stat groups built from the same MoneyPuck cache. Two pass a 5% false-discovery screen and neither is an improvement. Its stored deltas are of order 1e-7 or smaller, which I did not audit.

### 6.3 Bucket table: terciles on 90c+ legs

Cut points come from Dec 3–6 (223 legs). Rows are Dec 7–21. "vs mid" is hit rate minus mean mid in points, with a date-clustered standard error.

| Feature (signed toward the leg hitting) | Tercile | n | Hit % | Ask c | Mid c | vs mid |
|---|---|---|---|---|---|---|
| Opponent xG against (twin) | low | 96 | 94.8 | 92.2 | 91.3 | +3.5 ± 2.2 |
| | middle | 124 | 89.5 | 92.4 | 91.4 | −1.9 ± 3.5 |
| | high | 148 | 93.9 | 92.7 | 91.8 | +2.2 ± 2.6 |
| Opposing starter GSAx (twin) | low | 125 | 96.0 | 92.2 | 91.3 | +4.7 ± 2.0 |
| | middle | 92 | 89.1 | 92.9 | 91.8 | −2.7 ± 2.8 |
| | high | 151 | 92.1 | 92.5 | 91.5 | +0.5 ± 1.8 |
| Points per game, 2025-26 | low | 107 | 90.7 | 92.5 | 91.7 | −1.0 ± 2.0 |
| | middle | 124 | 94.4 | 92.2 | 91.3 | +3.1 ± 2.8 |
| | high | 111 | 91.9 | 92.8 | 91.8 | +0.1 ± 2.5 |
| Individual xG per 60, 2025-26 | low | 112 | 92.0 | 92.2 | 91.3 | +0.7 ± 1.4 |
| | middle | 115 | 88.7 | 92.2 | 91.3 | −2.6 ± 2.2 |
| | high | 115 | 96.5 | 93.1 | 92.1 | +4.4 ± 1.7 |
| On-ice xG share, 2025-26 | low | 110 | 90.9 | 92.3 | 91.4 | −0.5 ± 1.7 |
| | middle | 129 | 90.7 | 92.7 | 91.7 | −1.0 ± 2.6 |
| | high | 103 | 96.1 | 92.5 | 91.5 | +4.6 ± 1.5 |
| Points per game, snapshot (leaky) | low | 125 | 89.6 | 92.6 | 91.7 | −2.1 ± 1.9 |
| | middle | 122 | 94.3 | 92.1 | 91.1 | +3.2 ± 1.8 |
| | high | 125 | 94.4 | 92.8 | 91.8 | +2.6 ± 2.8 |
| Individual xG per 60, snapshot (leaky) | low | 130 | 88.5 | 92.2 | 91.3 | −2.8 ± 2.2 |
| | middle | 115 | 93.9 | 92.2 | 91.2 | +2.7 ± 2.1 |
| | high | 127 | 96.1 | 93.0 | 92.0 | +4.0 ± 1.8 |

- The goalie row is backwards: NO legs did best against the weakest opposing starters. That is noise, and it matches three earlier briefs that found no goalie effect on skater legs (CLA-110, CLA-120, CLA-189).
- Only the leaky snapshot row is monotone.
- Two leak-free cells stand out at about +4.5 points: the "high" third on individual xG per 60 and on on-ice xG share. In both, high means the weakest third of skaters on that measure, because the legs are NO legs. Twenty-one cells were examined, so one or two at this size are expected by chance. Section 6.4 follows them forward.

### 6.4 The two cells by date block and on a Dec 26 holdout

NO legs, ask 90c or more, quote narrower than 5c. The flag uses the fixed cut from Dec 3–6. Dec 26 was graded here from NHL box scores (sweater number plus surname from the ticker): 299 pre-game legs, 280 graded, 14 with no box match, 5 ambiguous.

**Flag A: prior-season individual xG below 0.591 per 60 minutes (at least 20 games).**

| Block | Flagged n | Flagged hit % | Flagged ask c | Other n | Other hit % | Other ask c |
|---|---|---|---|---|---|---|
| Dec 3–6 (cut set here) | 70 | 92.9 | 93.3 | 141 | 89.4 | 92.1 |
| Dec 7–9 | 27 | 96.3 | 92.7 | 50 | 84.0 | 91.8 |
| Dec 10–12 | 49 | 95.9 | 92.9 | 116 | 91.4 | 92.2 |
| Dec 16–21 | 39 | 97.4 | 93.7 | 61 | 93.4 | 92.6 |
| Dec 26 (holdout) | 27 | 100.0 | 94.1 | 61 | 95.1 | 92.5 |
| **Dec 7–26, after the cut** | **142** | **97.2** (4 misses) | **93.3** | **288** | **91.3** (25 misses) | **92.3** |

Same legs by price band and threshold, Dec 7–26:

| Slice | Flagged | Other |
|---|---|---|
| Ask 90–92c | 45 of 46 (97.8%) at 90.8c | 150 of 167 (89.8%) at 90.9c |
| Ask 93–95c | 76 of 78 (97.4%) at 94.0c | 102 of 109 (93.6%) at 93.8c |
| Ask 96–99c | 17 of 18 (94.4%) at 96.7c | 11 of 12 (91.7%) at 96.7c |
| NO 2+ points | 115 of 117 (98.3%) at 93.1c | 170 of 185 (91.9%) at 91.9c |
| NO 3+ points | 23 of 25 (92.0%) at 94.1c | 93 of 103 (90.3%) at 93.0c |

- Flagged legs beat other legs in all five blocks and in all three price bands. Against their own ask they ran +3.9 points after the cut and −0.4 in the block that set the cut.
- The plain 95% interval on 138 of 142 is 93.0% to 98.9%, which includes the 93.3c ask. Four or fewer misses in 142 legs at a 6.7% miss rate has a chance of 3.5% before any allowance for repeated players, same-date clustering, or having picked this cell out of 21.
- The gain is on NO 2+ legs. NO 3+ shows almost none (92.0% against 94.1c).
- It is a statement about low-shot-quality skaters (defencemen and depth forwards) versus scorers. It needs only a season file that is already downloaded, not an X account.

**Flag B: prior-season 5-on-5 on-ice xG share below 0.49.** Flagged against other, hit % (ask): Dec 3–6 91.1 (92.6) vs 90.3 (92.4); Dec 7–9 96.2 vs 84.3; Dec 10–12 98.0 vs 90.4; Dec 16–21 92.3 (92.9) vs 95.9 (93.0); Dec 26 24 of 25 vs 61 of 63. It reverses in the last two blocks. Rejected.

### 6.5 Starting-goalie probability and tail totals

The audit's other MoneyPuck idea is a "who starts" probability. A walk-forward version exists (CLA-189). Terciles of that probability, 3,760 team-games from 2025-26 and 2026-27:

| P(No. 1 starts) | n | Mean prediction | No. 1 started | Team allowed 5+ | NO Over 9.5 hit | NO Over 8.5 hit |
|---|---|---|---|---|---|---|
| Low (≤ 0.51) | 1,257 | 0.292 | 28.3% | 15.9% | 93.0% | 82.0% |
| Middle | 1,250 | 0.622 | 61.0% | 15.8% | 92.7% | 81.7% |
| High (> 0.67) | 1,253 | 0.750 | 73.1% | 14.0% | 92.5% | 82.3% |

The prior is calibrated (Brier 0.202 and 0.195 against 0.249 and 0.248 for the base rate) and does nothing for the tail-total booster: NO Over 9.5 is 93.0%, 92.7%, 92.5% across the bands. Earlier briefs found the same for the xG vetoes the booster builder already carries: games the xG veto refused hit NO Over 9.5 at 92.8% against 92.4% kept (CLA-094), and the twin of the top-five-of-slate veto removed 48% of games with no change, 90.9% against 91.0% (CLA-120).

## 7. Content test, NBA and the remaining handles

### 7.1 Hit-rate lights and team-total anchoring on NBA 90%+ legs

13,215 Kalshi NBA legs, Dec 3–25; quotes narrower than 5.5c and mid between 0.60 and 0.985; ten test dates from Dec 8.

| Feature | Handle it stands for | Leg class (mid ≥ 0.90) | n | Hit % | Mid % | Ask % | Base Brier | Δ feature ± SE |
|---|---|---|---|---|---|---|---|---|
| Last-10 hit share minus mid | Outlier, Props.cash | YES floors | 412 | 92.5 | 92.6 | 93.4 | 0.0692 | −0.00005 ± 0.00010 |
| | | NO ceilings | 1,041 | 94.0 | 93.6 | 94.5 | 0.0558 | 0.00000 ± 0.00005 |
| | | all test legs | 5,626 | 83.7 | 83.2 | 84.0 | 0.1299 | +0.00006 ± 0.00018 |
| Last-5 hit share minus mid | Outlier, Props.cash | YES floors | 418 | 92.6 | 92.6 | 93.4 | 0.0683 | −0.00008 ± 0.00009 |
| | | NO ceilings | 1,057 | 93.9 | 93.6 | 94.5 | 0.0576 | +0.00002 ± 0.00011 |
| | | all test legs | 5,720 | 83.7 | 83.2 | 84.0 | 0.1301 | −0.00002 ± 0.00023 |
| Team-total anchor tilt (points legs) | Dimers | YES floors | 79 | 91.1 | 91.7 | 92.5 | 0.0817 | +0.00077 ± 0.00042 |
| | | NO ceilings | 362 | 94.5 | 93.2 | 94.1 | 0.0524 | −0.00003 ± 0.00015 |
| | | all test legs | 2,086 | 82.3 | 82.3 | 83.1 | 0.1390 | +0.00046 ± 0.00026 |

- Halves for the last-10 light on 90%+ legs: −0.00002 ± 0.00003 (to Dec 16, n 849) and −0.00001 ± 0.00009 (after, n 604).
- A last-20 version could not be scored: too few dates have a 20-game history.
- The mid is already calibrated on these legs (92.5 against 92.6, 94.0 against 93.6). There is nothing for a hit-rate light to correct.
- The tracker panel has no `*PROT` tickers, so protected floors are not in this table. The sibling brief CLA-193 (finished during this run) scored lights on placed `*PROT` YES legs at 90c+ for Dec 21–26: green 64 of 73 (87.7%) at a 94.1c ask, yellow 89 of 100, red 45 of 52 (86.5%). A green light does not rescue a protected floor.

### 7.2 Handles with no new test here

| Handle | What it publishes | On-disk evidence | Result |
|---|---|---|---|
| Unabated | Median-to-mean inversion for alt rungs; recency-of-move book weights | CLA-189, 4,790 NBA rung ladders | Median and mean readings tie on floors; neither beats the rung's own mid |
| Dunks & Threes | NBA impact metric and projections | No file and no twin on disk | Untested |
| Pikkit | Bet tracking and copy-bet links | Nothing to grade | Not a probability source |
| Evolving-Hockey | xG, RAPM, deployment | Paid snapshot of Dec 26 plus as-of twins (CLA-094, CLA-120, CLA-157) | xG and goalie rows in 6.2; deployment null on 90%+ floors and ceilings (CLA-157) |

## 8. Impact on the things the brief prioritizes

| Priority | Finding |
|---|---|
| Protected star floors (`*PROT` on every YES player prop) | No handle publishes anything that helps them. Hit-rate lights do not separate placed `*PROT` floors (green 87.7%, red 86.5%; CLA-193). The NHL panel here is 98% NO legs. No change; `*PROT` stays mandatory. |
| Right-tail breakouts and NO ceilings | Brier unchanged in NHL and NBA. One NHL shadow flag (6.4) ranks NO points ceilings; it is not yet evidence. |
| Tail-total and spread boosters | Starter probability is flat against NO Over 9.5 (93.0 / 92.7 / 92.5). xG vetoes were already null. |
| Dabble 16-leg accuracy | No new Dabble test here. CLA-193 found Dabble NBA legs with a green last-10 light hit 62.5% on 64 legs against a builder probability of 62.4%, and red legs 54.5% on 44. The light adds nothing to the builder's number. Slips stay at exactly 16 legs. |
| Combo multiplier efficiency | At a 93.3c ask the add-on break-even bars from CLA-177 are 93.3% below 20x posted, 94.3% at 20–300x, 96.1% at 300–3,000x and 98.9% above. Flagged legs at 97.2% clear the first three on the point estimate; the lower bound of 93.0% clears none. |
| Pre-bet and post-mortem auditing | This is where an account list can help: a ledger of timestamped, gradable claims (section 9.3). The existing five-row claims file is the template. |

## 9. Recommendation and spec

### 9.1 Per-handle decision

| Handle | Probability input | List action |
|---|---|---|
| @MoneyPuckdotcom | Reject | Already scanned. Record it in `tracked_authors.json` at a new tier `data_source` so it stops being re-evaluated; do not queue specs from its posts unless they pass the claims gate. |
| @EvolvingHockey | Reject | Optional `data_source` entry once someone confirms the handle on X. Expect near-zero yield: no post has surfaced in six scans. |
| Unabated, Outlier, Props.cash, Dimers | Reject | Do not add until the handle is verified by hand. Their ideas are already tested. Product accounts add scan volume. |
| Dunks & Threes | Untested | Same. If added, the only useful output is a dated projection that can enter the claims ledger. |
| Pikkit | Not applicable | Skip. |

### 9.2 Feature definitions and thresholds (shadow only)

```
flag NHL_NO_PTS_LOW_IXG
  universe : Kalshi NHL player-points legs, side NO, threshold 2+ (3+ logged, reported separately)
  price    : last pre-game ask >= 0.90 and (ask - bid) < 0.05
  feature  : ixg60 = I_F_xGoals / icetime * 3600
             from the finished prior-season MoneyPuck skater file, situation "all", games_played >= 20
  flag     : ixg60 < 0.591            (cut fixed on Dec 3-6, 2026; never refit in shadow)
  unknown  : no prior-season row, fewer than 20 games, or two skaters share the name
  use      : none in production. In shadow it is a ranking note among NO ceilings that already pass every gate.
```

If a flagged ceiling's player is at the exposure cap, the shadow note points to a different flagged player; it never suggests a tighter rung.

```
claims gate for X posts (list hygiene)
  a post becomes a live hit only if it states
    (1) a probability or a projected stat with a line,
    (2) for a named game in NBA, NFL, NHL, NCAAB, NCAAF or MLB,
    (3) posted before that game starts (post created_at < start time),
    (4) from an account that has made at least 10 such claims (else log only).
  everything else is logged and not triaged.
```

### 9.3 Shadow-output schema

`research/shadow/nhl_no_pts_low_ixg_shadow.jsonl`, one row per eligible leg per slate:

| Field | Type | Meaning |
|---|---|---|
| `slate_date` | string | Pacific date of the game |
| `leg` | string | Kalshi ticker plus side |
| `player`, `team`, `threshold` | string, string, int | From the tracker row |
| `logged_at`, `tip` | ISO time | Quote time and game start; `logged_at < tip` required |
| `ask`, `bid`, `mid` | number | Last pre-game quote |
| `ixg60_prior` | number or null | Feature value |
| `flag` | true, false or null | null is unknown |
| `cut` | number | 0.591 |
| `source_file`, `source_season` | string, int | MoneyPuck file name and season |
| `result` | 1, 0 or null | Filled by the grader the next morning |
| `on_ticket` | bool | Whether the leg was on a placed ticket (read from the ledger, never written) |

`research/shadow/handle_claims_shadow.jsonl`, one row per gradable claim (superset of the existing claims CSV):

| Field | Type | Meaning |
|---|---|---|
| `handle`, `post_id`, `created_at` | string | Source |
| `sport`, `game`, `start_time` | string | Six core sports only |
| `player`, `market`, `line`, `side` | string, string, number, string | The claim |
| `claim_p` | number | Published probability |
| `market_p_post`, `kalshi_mid_asof` | number or null | Market number in the post; our own mid at `created_at` |
| `pre_game` | bool | `created_at < start_time` |
| `outcome`, `hit` | string, 0 or 1 | Filled after settlement |

### 9.4 Prototype

`CLA-197_scripts/cla197_handle_shadow_proto.py` holds the MoneyPuck loader, the flag function, a claims-text extractor and a `--selftest`. It reads CSV and JSON only and writes only under `--out`. **It was not executed** (Python is refused in this runner). The `jq` programs in `CLA-197_scripts/README.md` are the executed reference.

Core of the flag:

```python
IXG60_CUT, MIN_GP, MIN_ASK, MAX_WIDTH = 0.591, 20, 0.90, 0.05

def flag_leg(leg, ixg_prior):
    if leg["market"] != "player_points" or leg["side"] != "no":
        return None
    if leg["ask"] < MIN_ASK or leg["ask"] - leg["bid"] >= MAX_WIDTH:
        return None
    v = ixg_prior.get(norm_name(leg["player"]))      # None if missing, short season or duplicate name
    return {"leg": leg["leg"], "ixg60_prior": v, "cut": IXG60_CUT,
            "flag": None if v is None else v < IXG60_CUT}
```

### 9.5 Promotion criteria

**Shadow flag `NHL_NO_PTS_LOW_IXG`** (counting only slates from Dec 27, 2026 on; cut frozen):

1. At least 300 flagged NO 2+ legs over at least 20 dates and at least 60 distinct players.
2. Flagged hit rate minus mean ask at least +2.0 points, with the date-clustered 95% lower bound above zero.
3. Flagged minus other legs positive in at least four of five consecutive equal blocks.
4. The same sign with an as-of current-season xG rate built from play-by-play (`CLA-120_scripts/shots.jsonl`), so the effect is not an artifact of one prior-season file.
5. If all four hold, promote as a ranking preference among eligible NO ceilings only. It never becomes a probability offset and never overrides a gate.

Kill rule: stop tracking if after 150 flagged legs the flagged hit rate is below the mean ask.

On 300 independent legs at a 93.3c ask, criterion 2 needs 287 or more hits. With no true edge that happens 5.7% of the time; at a true 95.5% it happens 52% of the time; at the observed 97.2% it happens 95.5% of the time. Criteria 3 and 4 are there to bring the false-pass rate down further. Repeated players mean the legs are not independent, so treat these as rough.

**A handle as a probability source** (any account, including the candidates):

1. At least 200 graded pre-game claims in the six core sports over at least 20 dates.
2. Brier of the claim below Brier of our last pre-game mid on the same legs, date-clustered z at or below −2, and negative in both halves.
3. On claims at 90% or above: hit rate minus mid at least +1.5 points with a lower bound above zero.
4. Until then the account is reference material. No account on the list is close: the largest claims file has five rows.

## 10. Limits

- Handles were not checked on X. Web access is outside this brief's file-only scope, so six handles remain unverified.
- The X log covers six scan dates. Cohort yields after Dec 23 have a one-to-three-day window.
- Twenty tracked authors have no add date; cohort assignment for six of them is inferred from their first post of interest.
- Verdict classes come from the first verdict line under each heading in `MASTER_FINDINGS.md`. Three specs did not expose one.
- The NHL panel is one season, 14 dates plus one holdout date, and almost entirely NO points legs. It says nothing about shots or goals legs or YES floors.
- Flag A was selected after the fact from 21 cells. The Dec 26 holdout is a single date on which NHL legs in general ran above price (89 of 92).
- The Dec 26 grading matched 280 of 299 legs; 19 were dropped, not imputed.
- Dunks & Threes has no data on disk. Its row is "untested", not "null".
- The prototype Python was not run.

## 11. Files

`research/claude_architect/reports/CLA-197_scripts/`:

| File | Rows | Content |
|---|---|---|
| `posts.jsonl` | 2,038 | `seen_posts.json` flattened (the original stops `jq` on a broken escape at line 10,597) |
| `mp_feat.jsonl` | 3,546 | MoneyPuck skaters 2025 and 2026, situations `all` and `5on5`, 16 fields |
| `nhl_legs.jsonl` | 2,136 | Graded NHL points legs with mid, width, twins and signed MoneyPuck features |
| `nhl_wf.jsonl` | 11 | Walk-forward result per NHL feature |
| `nhl_dec26_log.jsonl`, `nhl_dec26.jsonl` | 1,337 / 299 | Dec 26 tracker rows; last pre-game quote per leg graded from box scores |
| `nba_wf.jsonl`, `nba_wf_fr.jsonl` | 2 / 1 | Walk-forward result per NBA feature |
| `README.md` | — | Programs as run, with check values |
| `cla197_handle_shadow_proto.py` | — | Unexecuted prototype |
