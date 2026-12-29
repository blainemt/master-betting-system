# CLA-203 — Walk-Forward Validation: Linked GitHub repositories (ranked by best thread score)

Date: 2026-12-27. Author: Claude (Chief Quant & Pre-Live Auditor). Research only: no database opened, no production file edited, no order or RFQ sent, no git state changed, no web fetch.

## Executive summary

1. **Verdict: REJECT for every probability, selection and sizing use.** Nothing in the 62-repository list improves realized hit rate, calibration or Brier score of 90%+ legs, protected floors, NO ceilings, tail-total boosters or Dabble 16-leg slips. One audit procedure is worth keeping (item 8).
2. **The topic is a link list, not a hypothesis.** It is a heading of `research/discovery/reddit_alpha/catalog.md` (line 628). The ranking is a keyword-and-link heuristic that itself awards points for containing a GitHub link (`harvest_reddit_alpha.py:427`), so rank is not evidence. Only 3 of the 62 READMEs are saved on disk.
3. **Top-ranked repo (sports-quant, NFL over/under, claimed 59.0% on 290 picks).** A leak-free walk-forward twin of its recipe (50 seeded boosted-tree models, top 3 by season-weighted accuracy, full consensus) hit **51.6% on 3,084 consensus picks, 2010–2026**, below the 52.4% break-even: −$447 at a $10 flat stake. In the repo's own window (2017–2024) it hit 53.3%; in the two seasons after the post, 47.9% (363 picks).
4. **The 2017–2024 result is an era effect.** 68% of consensus picks were unders; under picks hit 54.1% in 2017–2024, 50.0% in 2010–2016 and 45.6% in 2025–2026. Brier score against a coin flip: −0.00003 (z = −0.1).
5. **Both faults the thread's reviewer named reproduce on our data.** Recomputing team scoring ranks after the same-day game lifts consensus accuracy to 68.4%, and produces the author's "early season is stronger" pattern (80.5% in weeks 1–4, 64.4% after; the clean run shows 50.7% and 51.9%). Keeping only score bins that were profitable in hindsight turns 51.6% into 52.8%; the same rule applied walk-forward gives 49.1%.
6. **Real Kalshi legs.** Agreement between the production model and the mid adds nothing to the mid: legs both rate 90%+ hit 94.2% against a 93.9% mid (4,912 legs), legs only the model rates 90%+ hit 83.6% against an 84.5% mid. A "profitable bin" filter gains +2.2 pp in hindsight and −1.0 pp walk-forward; a simulation with true probability equal to the mid fabricates +2.0 pp from the hindsight filter alone.
7. **Boosters, Dabble, MLB.** Consensus direction does not improve NFL tail-total legs (Brier +0.00002 on 18,950 legs at 90%+, z = 1.5 worse). A bin filter on the six-sport tail tables is +1.3 pp in hindsight and −0.1 pp walk-forward. Dabble top-16 by agreement of estimators hits 69.5% against 70.4% for the engine (26 slates, 0 perfect slips either way). The third-ranked repo's pitcher run-suppression idea worsens MLB NO-over Brier (z = 1.6 to 2.2).
8. **What to keep: a four-part selection audit** (same-day shift test, shuffled-feature control, hindsight-versus-walk-forward filter with a calibrated-null simulation, duplicate-ticket check). It caught a false positive inside this brief: a placed-leg "positive record" gate at z = 2.5 fell to z = 0.75 on unique legs.
9. **Standing rules are unchanged:** price and rank by `min(model, mid)`, keep the `*PROT` YES floor at 96c+ (placed `*PROT` YES at 90c+ hit 87.5% against a 93.3c ask on 264 ticket-legs in this test window).

---

## 1. What this topic is

### 1.1 A heading, not a hypothesis

`research/claude_architect/auto_replenish.py:117-129` turns every level-2 and level-3 heading of five discovery notes into a "Walk-Forward Validation: <heading>" brief; `reddit_alpha/catalog.md` is the fifth file in that list (line 118) and the regex is at line 123. "Linked GitHub repositories (ranked by best thread score)" is the heading at `research/discovery/reddit_alpha/catalog.md:628`. Lines 630–691 are 62 bullet links. There is no claim, threshold or feature in the section.

### 1.2 What the ranking measures

`research/discovery/reddit_alpha/harvest_reddit_alpha.py`:

- `score()` (lines 412–445) sums keyword weights, then adds **5 points per GitHub link, up to 10** (line 427), 3 per blog or paper link (lines 428–429), 2 for a formula-like string (lines 430–432), up to 5 for Reddit score and up to 3.5 for comment count on a log scale (lines 433–436), and 1.5 for a long post (lines 439–440).
- A repository's "best thread score" is the maximum of that number over the threads linking it (line 651); the list is sorted on it (line 692).

So the rank rewards a post for containing a repository link and betting vocabulary. It carries no information about whether the method works. The catalog's own caveat says the same (`catalog.md:96`: "most 'profitable model' posts are self-reported; several were challenged in comments for leakage or variance").

### 1.3 Triage of the 62 entries

Classification is from the catalog titles and the saved thread text in `posts.jsonl`; I did not fetch any repository (web access is withheld in this runner). Soccer, tennis and other out-of-scope sports are listed only to record that they were excluded; I did not analyse them.

| Group | Count | Entries (rank in the list) | Treatment here |
|---|---:|---|---|
| Six-sport model or metric with a testable idea | 10 | sports-quant (1), Bernoullis-on-the-Mound (3), mlb-elo-demo-2025 / playerElo_2019 / playerElo (5–7), nba-prop-prediction-model (9), Pitcher-Deception-Score (10), hotstreakfront (23), TVRPlus (27), fatigueDetector (28) | §4.1–4.2 and §4.7 tested here; the rest mapped to earlier verdicts in §4.8 |
| Six-sport descriptive or one-off analysis | 9 | pitch-classifying gist (11), Beyond-Anthony-Edwards (16), bb (19), nba-rewind (20), MLB-Gwynn-Rule-Leaderboard, checktheball, three PrestinCatron30 repos | No pre-game probability content |
| Six-sport data tooling | 20 | statcast-lab, nba-sql, what-a-sabermetric-gameday, python-mlb-statsapi, ninelens, NBAdbToolbox, nba_api, swar/nba, NBA-Analytics-App, NBA-PBP-Scrape, nba-data-explorer, nfl-data-pipeline, Postgame-Stats-Api, nflfastpy, nba_scraper, ffdb, beisbol-analitica, wpybl, google-cloud-mlb-hackathon, mcp_auto_register | Nothing to validate; the same feeds are already on disk (nflverse, ESPN summaries, Stats API) |
| Odds and prediction-market tooling | 11 | manometer-agent (8), prediction-terminal, oddscli, pmxt, pinnacle-odds-benchmark, sports-betting, kaarme-bet-scraper, SBRscraper, arbitrage-scanner, polymarket-wallet-auditor, OpenPoly | No leg-probability content. manometer-agent places bets from a browser extension: out of bounds for this program |
| Out-of-scope sport | 6 | football-market-residual-quant (2), oddsquant-football-clv-sample (4), statsbomb/open-data, analytics-handbook, tennis_atp, CollegeBaseballStatsPackage | Excluded by the standing six-sport rule |
| Not a repository or not sport | 6 | bare `github.com/`, bare `gist.github.com`, two user profiles (mitch11223, UTXOnly), quant-job-market, learn_data_science_through_sports | Nothing to test |

READMEs saved on disk (`raw/links/`): sports-quant (`link_869f65e26bed.md`), Bernoullis-on-the-Mound (`link_93e6a4b484d1.md`) and the soccer repo ranked second (`link_e34dd5252d52.md`, identified by its URL and not read further).

Two of the top four repositories by score are soccer. The highest-ranked in-scope repository is also the one whose headline result was taken apart in its own thread.

### 1.4 The recipes I extracted

| ID | Recipe | Source | Where tested |
|---|---|---|---|
| A | 50 seeded boosted-tree models retrained walk-forward; drop models at or below 50% trailing accuracy; keep the top 3 by season-weighted accuracy; pick only when all 3 agree | sports-quant README ("Technical Details" table) and thread 1r21vru | §4.1 |
| B | "Algorithm score" = 0.40 / 0.35 / 0.25 blend of each top model's historical accuracy in its confidence bin; keep the score bins that were profitable | same; the reviewer's comment says the bins above 52.5% were chosen "with full hindsight" | §4.1, §4.4 |
| C | Use the consensus direction on tail-total booster legs | my extension of A to the legs this program plays | §4.2 |
| D | Consensus of independent estimators on real legs | A applied to production `cal_p`, the Kalshi mid and a walk-forward cell record | §4.3, §4.6 |
| E | Pitcher run-suppression ranking (Bernoulli reference model) | Bernoullis-on-the-Mound README line 250 | §4.7 |

The thread's reviewer (u/Delicious_Pipe_1326, top comment) named two faults and two controls, which I ran as stated: the ranking step "updates each team's feature values with that day's game data before computing the rankings"; the simulation "filters to only include algorithm score bins that hit >52.5% actual accuracy across the full sample"; "trace every single feature back to its source"; and "run your full pipeline on shuffled random features". The author accepted both faults in his reply.

### 1.5 Relation to briefs on the same catalog

- CLA-096 (§2.4 and rows R-17, R-24, M-1) recorded the leak critique from the thread and showed the NFL closing total is equally accurate early and late in the season. It did not rebuild the recipe.
- CLA-202 §4.1 ran the two-estimator agreement gate (model and mid) on tracked legs for Dec 3–25 and reached the conclusion of §4.3 here on a different window. The two tables agree: the agreement set hits its mid.
- CLA-196 tested the mirror image of recipe B (auto-block categories with a negative record) and found it anti-predictive on tracked legs.

New in this brief: the leak-free rebuild of the top-ranked recipe on 17 NFL seasons with leak and shuffled-feature controls, the era decomposition, the hindsight-versus-walk-forward measurement with a calibrated-null simulation on three panels, the duplicate-ticket false positive, the Dabble agreement test and the MLB run-suppression test.

---

## 2. Data and method

| Panel | File | Rows used | Dates | Sports |
|---|---|---:|---|---|
| NFL games with closing total and spread, as-of features | `CLA-086_scripts/nfl_feat.jsonl` | 7,504 (5,985 scored, 2004–2026) | 1999–2026 | NFL |
| NFL tail-total legs with an as-of pooled table probability `p0` | `CLA-086_scripts/nfl_wf_legs.jsonl` | 32,137 `TC`/`TF` legs joined (4,591 games × 7 classes) | 2010–2026 | NFL |
| Tracked Kalshi legs (last pre-game ask, mid, production `cal_p`, result) | `CLA-186_scripts/base.jsonl` | 26,950 at quote width ≤ 5c; 18,421 test | Dec 3–26, 2026 (21 slates, first 7 train-only) | NBA, NCAAB, NHL |
| Placed ticket legs | `CLA-103_scripts/panel_plc.jsonl` | 7,628; 2,776 test rows asked 90c+ | Oct 21–Dec 25 (first 10 dates train-only) | NBA, NFL, NHL, NCAAB, NCAAF |
| Six-sport research tail predictions at 90%+ | `CLA-183_scripts/tails.jsonl` | 173,003; 136,844 test | 2010–2026 by source | all six |
| Graded Dabble legs with walk-forward engine outputs | `CLA-111_scripts/wf_legs.jsonl` | 962; 26 test slates with 16+ legs | Oct 21–Dec 25 | NBA, NHL, NFL |
| MLB starter lines and games; NO-over tail legs | `research/freebuff_runs/fbq529_work/box_starters_*.parquet`, `games_*.parquet`; `CLA-086_scripts/mlb_wf_legs.jsonl`, `mlb_wx_clean.jsonl` | 4,367 games with both starters at 3+ earlier starts; 39,810 legs | 2023–Aug 2025 | MLB |

Method, common to every test:

- **Chronological walk-forward.** Every prediction on date *t* uses only rows dated before *t*. NFL models are refit three times per season (before weeks 1, 7 and 13) on all earlier games.
- **Metrics.** Hit rate, mean claimed probability or price, gap (hit − claim, pp), Brier score, paired Brier difference. Standard errors are clustered: by season-week for NFL, by slate date for Kalshi, Dabble and MLB legs, by the source's cluster key for the tail tables.
- **Dollars.** NFL over/under results are stated at a $10 flat stake at −110 ($10 to win $9.09).
- **Controls.** Each NFL run is repeated with (a) team scoring ranks recomputed after the same-day game, and (b) every feature column permuted.

**Substitution to note.** XGBoost is not installed here (numpy and pandas only). The twin uses my own histogram gradient-boosted trees: depth 2, 25 rounds, learning rate 0.1, 16 quantile bins, row subsample 0.8 per round, a fixed random 70% of the 35 features per model slot. The repo's hyperparameters and feature list (PFF team grades, Pro Football Reference box data) are not on disk, so this is a twin of the *procedure*, not of the fitted model. PFF grades are not available as-of; the twin uses season-to-date points for and against, total-versus-close residuals, over rate, last-3 totals, previous-season means, their weekly ranks, rest, roof, division, quarterback-change flags, closing total and spread. The season weight (0.7 per season back) and the confidence-bin edges are my assumptions. The same-day-leak run doubles as a positive control for the learner: given a feature that does carry information, the same code reaches 68% and well-ordered confidence bins, so the flat clean result is not a weak-learner artefact.

---

## 3. Results at a glance

| Recipe | Leg type | Test size | Result against the benchmark | Verdict |
|---|---|---|---|---|
| A, top-3 consensus | NFL over/under at the close | 3,084 picks, 2010–2026 | 51.6% (break-even 52.4%); −$447 at $10 | Reject |
| B, profitable score bins | NFL over/under | 835 hindsight / 401 walk-forward picks | 52.8% hindsight, 49.1% walk-forward | Reject |
| C, consensus direction | NFL tail-total boosters at 90%+ | 18,950 legs | Brier +0.00002 (z = 1.5 worse) | Reject; one shadow column |
| D, model-and-mid consensus | Tracked Kalshi 90%+ legs | 6,760 legs, 14 dates | Hits what the mid says in every cell | Reject |
| B on real legs | Kalshi legs asked 90c+ | 6,702 tracked; 2,128 unique placed | +2.2 pp hindsight, −1.0 pp walk-forward | Reject |
| B on tail tables | Six-sport boosters | 136,844 legs | +1.3 pp hindsight, −0.1 pp walk-forward | Reject |
| D on Dabble | 16-leg slips | 26 slates, 416 legs | 69.5% against 70.4% for the engine; 0 perfect | Reject |
| E, run suppression | MLB NO-over tails | 25,670 walk-forward legs | Brier worse, z = 1.6 to 2.2 | Reject |

---

## 4. Results in detail

### 4.1 Recipe A and B on the repo's own target: NFL over/under at the close

Script: `CLA-203_scripts/nfl_seed_ensemble_wf.py` (modes `clean`, `leak`, `shuffle`; 50 model slots; 5,985 games scored). Pushes are excluded.

**All seasons 2010–2026**

| Selection | Clean: picks | Clean: hit | Clean: $ at $10 | Same-day leak: hit | Shuffled features: hit |
|---|---:|---:|---:|---:|---:|
| Every game, mean of 50 models | 4,546 | 51.58% (SE 0.76) | −$692 | 65.93% | 49.56% |
| Top-3 consensus | 3,084 | 51.62% (SE 0.94) | −$447 | 68.42% (3,619 picks) | 47.99% (2,338 picks) |
| Top 3 disagree (first model's pick) | 1,462 | 50.48% (SE 1.27) | −$531 | 51.46% | 50.82% |
| Consensus + score bins profitable in hindsight | 835 | 52.81% (SE 1.76) | +$69 | 68.57% | 61.54% (26 picks) |
| Consensus + score bins profitable on earlier data only | 401 | 49.13% (SE 2.40) | −$249 | 68.51% | 3 picks |

**By window (clean run)**

| Window | Every game | Top-3 consensus | Hindsight bins | Walk-forward bins | Brier, model − coin |
|---|---|---|---|---|---|
| 2017–2024 (the repo's window) | 53.18% of 2,187 | 53.26% of 1,487 (+$250) | 53.55% of 1,449 (+$325) | 51.01% of 247 (−$65) | −0.00062 (z = −1.1) |
| 2025–2026 (after the post) | 49.51% of 513 | 47.93% of 363 (−$308) | 2 picks | 45.45% of 11 | +0.00100 (z = 0.8) |
| 2010–2026 | 51.58% of 4,546 | 51.62% of 3,084 (−$447) | 52.81% of 835 | 49.13% of 401 | −0.00003 (z = −0.1) |

Findings:

1. **The claimed 59.0% does not survive a leak-free build.** The honest twin is 51.6% over 17 seasons and loses money at −110. In the repo's window it reaches 53.3%, which is about half of the claimed margin over break-even, and it loses in the two seasons since.
2. **The 2017–2024 number is an "unders" era, not skill** (`quick_checks.py`, Q1). 68% of consensus picks were unders in every era. Under picks hit 50.0% of 818 in 2010–2016, 54.1% of 1,009 in 2017–2024 and 45.6% of 274 in 2025–2026; the league under rate in those eras was 49.1%, 51.9% and 47.4%. A model that leans under looks good while unders run hot.
3. **Consensus does not sharpen.** Where the top 3 agree: 51.6%. Where they disagree: 50.5%. The difference is 1.1 pp with a standard error near 1.6.
4. **Higher model confidence is not more accurate** (clean, 2010–2026): top-3 mean confidence 50–55%: 51.6% of 2,745; 55–60%: 50.6% of 328; 60–65%: 11 picks. The author reported the same ("extreme model confidence underperforms") and called it a calibration problem. Trees refit on 3,000–7,000 games against a 50/50 line produce confidence numbers that carry no information.
5. **The hindsight score-bin filter adds 1.2 pp of accuracy that is not there walk-forward** (52.8% against 49.1%). With permuted features the same filter still finds 26 picks at 61.5%.
6. **The same-day leak reproduces the author's "interesting findings".** With ranks recomputed after the day's game: consensus 68.4%; weeks 1–4 at 80.5% against 64.4% later; accuracy rising smoothly with confidence (95.9% at 70–80%). The clean run shows none of this (weeks 1–4: 50.7%; weeks 5+: 51.9%). **"Stronger early in the season" is the fingerprint of a cumulative-stat leak**: one game is a large share of a season-to-date average in week 2 and a small share in week 15. My leak is stronger than the repo's (it leaks points, theirs leaked PFF grades), so the level is higher than their 59%; the shape is the same.

### 4.2 Recipe C: consensus direction on NFL tail-total boosters

Legs are those of CLA-086: `TC`k = NO Over (close + k), `TF`k = YES Over (close − k), each with the pooled as-of table probability `p0`. "Agree" means the top-3 consensus points the leg's way (under for `TC`, over for `TF`). 4,591 games per class, 2010–2026.

| Class | Table p0 | Agree: n, hit, gap (SE) | Against: n, hit, gap (SE) | No consensus: n, hit, gap (SE) |
|---|---:|---|---|---|
| TC17 | 88.4% | 2,121, 89.39%, +0.93 (0.66) | 992, 90.42%, +1.99 (0.92) | 1,478, 88.09%, −0.35 (0.85) |
| TC21 | 92.7% | 2,121, 93.40%, +0.71 (0.52) | 992, 94.76%, +2.08 (0.71) | 1,478, 92.29%, −0.39 (0.68) |
| TC24 | 94.9% | 2,121, 95.76%, +0.89 (0.43) | 992, 95.97%, +1.12 (0.62) | 1,478, 94.45%, −0.40 (0.60) |
| TC28 | 97.1% | 2,121, 97.60%, +0.49 (0.33) | 992, 97.88%, +0.79 (0.44) | 1,478, 96.68%, −0.41 (0.45) |
| TF14 | 86.4% | 992, 88.71%, +2.31 (0.99) | 2,121, 86.14%, −0.25 (0.76) | 1,478, 86.06%, −0.34 (0.89) |
| TF17 | 91.3% | 992, 92.74%, +1.42 (0.74) | 2,121, 91.37%, +0.05 (0.62) | 1,478, 91.47%, +0.15 (0.71) |
| TF21 | 95.7% | 992, 96.37%, +0.69 (0.58) | 2,121, 95.62%, −0.05 (0.45) | 1,478, 95.74%, +0.06 (0.52) |

- **NO-over ceilings:** legs where the consensus points *against* the leg (over) hit more often than legs where it agrees, in all four classes. The direction carries no usable information for ceilings.
- **YES-over floors:** "agree" runs +0.7 to +2.3 pp. The shuffled-feature control produces cell gaps of the same size in the opposite cell (TF14 +2.25 (0.80), TF17 +2.52 (0.61), TF21 +1.30 (0.43) for "against"), so a 2 pp cell gap on these tables is within what a season-correlated partition of noise produces.

**Walk-forward shift.** `logit(p) = logit(p0) + β × signal`, with `signal = 0.5 − pbar` for `TC` and `pbar − 0.5` for `TF` (`pbar` = mean of the 50 models), β fitted on earlier seasons only, 2013–2026 tested:

| Set | Legs | Hit | Table p0 | Brier table | Brier shifted | Difference (SE) | z |
|---|---:|---:|---:|---:|---:|---|---:|
| All `TC` | 15,160 | 93.94% | 93.33% | 0.05614 | 0.05618 | +0.00004 (0.00003) | 1.4 |
| All `TF` | 11,370 | 91.26% | 91.11% | 0.07844 | 0.07844 | +0.00001 (0.00003) | 0.2 |
| Table p0 ≥ 0.90 | 18,950 | 94.70% | 94.36% | 0.04986 | 0.04988 | +0.00002 (0.00001) | 1.5 |

No improvement. The fitted β for `TC` is negative in 14 of 14 folds (the wrong sign for the recipe), and positive for `TF` in 13 of 14.

**Rank-based gate, table p0 ≥ 0.90, 2013–2026** (`quick_checks.py`, Q2). Gap is against a table banded by closing total (four bands, shrunk with weight 200), to remove any total-level effect:

| Slice by signal within season and class | Legs | Hit | Gap vs banded table (SE) | Shuffled control |
|---|---:|---:|---|---|
| Top fifth (signal most favourable) | 3,815 | 95.62% | +1.03 (0.42) | +0.36 (0.50) |
| Middle three fifths | 11,370 | 94.31% | −0.24 (0.28) | −0.14 (0.29) |
| Bottom fifth | 3,765 | 94.93% | +0.39 (0.49) | +0.76 (0.48) |

By half: 2013–2019 top fifth +1.25 (0.54) against −0.33 (0.36) for the rest; 2020–2026 +0.82 (0.64) against +0.15 (0.33). By family: `TC` top fifth +1.01 (0.57), `TF` +1.07 (0.67).

Reading: the top fifth is about 1.3 pp above the middle (z near 2.5). Against that: the bottom fifth is also above the middle, the noise control reaches +0.76 in one fifth, the `TC` result contradicts the sign of its own fitted slope, the linear shift does not improve Brier, and this was one of several cuts I looked at. The benchmark is also a line-relative table, not a Kalshi tail price; CLA-086 and CLA-078 found those prices close to these tables. **Not promotable. Logged as one shadow column (§6.3) with a pre-set pass rule.**

### 4.3 Recipe D on real Kalshi legs: does agreement between estimators help?

`real_leg_consensus_and_bins.py`, E2a. Tracked legs, 14 test dates (Dec 10–26), quotes no wider than 5c. Three votes at 0.90: production `cal_p`, the mid, and the walk-forward hit rate of the leg's sport × family × side × mid-band cell (50+ earlier legs).

| Set | Legs | Hit | Mean mid | Gap vs mid (SE) | Brier of mid |
|---|---:|---:|---:|---|---:|
| Model ≥ 0.90 and mid ≥ 0.90 | 4,912 | 94.24% | 93.89% | +0.35 (0.21) | 0.0538 |
| Model ≥ 0.90 only | 1,012 | 83.60% | 84.50% | −0.90 (1.04) | 0.1303 |
| Mid ≥ 0.90 only | 836 | 92.94% | 93.01% | −0.07 (0.50) | 0.0650 |
| 3 of 3 votes | 2,688 | 95.31% | 95.15% | +0.16 (0.30) | 0.0443 |
| 2 of 3 votes | 2,639 | 93.22% | 92.74% | +0.47 (0.36) | 0.0630 |
| 1 of 3 votes | 1,433 | 85.83% | 86.50% | −0.67 (0.88) | 0.1154 |

Within legs the mid rates 90%+, by sport: NBA all-three 93.99% against a 94.38% mid (1,131 legs) and not-all-three 92.46% against 92.31% (1,498); NCAAB 96.33% against 95.89% (1,445) and 92.99% against 92.88% (1,412); NHL 95.5% against 93.4% (112) and 97.3% against 91.8% (150; NHL legs ran above price all month, as CLA-183 recorded).

**Every cell hits what the mid says.** The consensus set hits more often only because its mid is higher. A leg the model alone rates 90%+ is an 84% leg. This is the `min(model, mid)` rule of CLA-184 seen from another side; consensus adds nothing to it. On this set the model claims 94.38% and the mid 93.89%, against 94.24% realised.

### 4.4 Recipe B on real legs: "keep the bins that have been profitable"

**Tracked legs asked 90c+** (E2b; 54 bins of sport × family × side × ask band; a bin qualifies with 50+ legs and hit − ask above +1 pp). 6,702 test legs, 14 dates; all legs: 93.35% against a 94.11c ask (−0.77 pp, SE 0.24).

| Filter | Legs | Hit | Mean ask | Gap vs ask (SE) |
|---|---:|---:|---:|---|
| Bins chosen on the whole test sample (hindsight) | 1,300 | 95.38% | 93.17c | +2.21 (0.75) |
| Bins chosen on earlier dates only (walk-forward) | 641 | 92.67% | 93.67c | −1.00 (1.05) |
| Walk-forward, not selected | 6,061 | 93.42% | 94.16c | −0.74 (0.23) |
| Chosen on first 7 dates, scored on those dates | 608 | 95.07% | 92.50c | +2.56 (1.33) |
| Same bins scored on the last 7 dates | 469 | 92.96% | 92.48c | +0.49 (1.87) |

Bin gaps do not persist: correlation between halves −0.02 over 22 bins; 9 of 22 keep their sign.

**Calibrated-null simulation.** Drawing every outcome from the leg's mid (so no bin has any edge and the true gap against the ask is −1.01 pp), the hindsight filter still "finds" bins averaging **+1.98 pp** over about 917 legs (95th percentile +2.63 pp; 400 draws). The observed +2.21 pp sits inside that range. The filter manufactures roughly 3 pp from nothing on a panel this size.

**Six-sport tail tables** (`followups.py`, F2; 70 bins of source × probability band; 100+ rows; five chronological blocks per source, blocks 2–5 tested; 136,844 rows):

| Filter | Rows | Hit | Claimed | Gap (SE) |
|---|---:|---:|---:|---|
| All test rows | 136,844 | 94.54% | 94.50% | +0.04 (0.09) |
| Hindsight bins | 5,719 | 95.77% | 94.45% | +1.31 (0.27) |
| Walk-forward bins | 11,820 | 92.66% | 92.78% | −0.11 (0.27) |

Walk-forward selected rows by sport: MLB −0.37 (0.35) on 7,998; NFL +0.48 (0.52) on 2,377; NCAAB −0.03 (0.94) on 911; NCAAF +2.14 (1.37) on 266 with 12 clusters; NBA +1.96 (1.55) on 143; NHL −2.60 (2.64) on 125. None is distinguishable from its sport's overall gap.

**Placed legs asked 90c+** (bins add the `*PROT` flag; 30+ earlier legs). On ticket-leg rows excluding `*PROT` YES, bins with a positive earlier record ran +1.26 pp (SE 0.62, 556 rows) against −0.57 for the rest: difference +1.82 (SE 0.74, z = 2.5), same sign in both halves. This looked like a result. It is not:

| Version (`placed_record_check.py`) | Rows | Selected | Selected gap | Rest gap | Difference (SE) | z |
|---|---:|---:|---:|---:|---|---:|
| Ticket-leg rows | 2,512 | 556 | +1.26 | −0.57 | +1.82 (0.74) | 2.5 |
| Approximately unique legs | 2,128 | 383 | −0.51 | −1.36 | +0.85 (1.12) | 0.75 |
| Unique legs, 50+ earlier legs required | 2,128 | 228 | −0.96 | −1.24 | +0.27 (1.45) | 0.2 |

The same winning leg sits on several tickets, so it is counted several times in both the record and the test. CLA-106 found 61% of misses duplicated across tickets; the same holds for hits. The panel has no player field, so "unique" is date × game × family × side × `*PROT` × ask × result (2,562 of 2,998 rows); the true count of unique legs is somewhat lower still.

### 4.5 Protected floors and NO ceilings in these panels

Placed legs asked 90c+, test window (31 dates), ticket-leg rows:

| Group | Rows | Dates | Hit | Mean ask | Gap (SE) | Positive-record bins | Negative-record bins |
|---|---:|---:|---:|---:|---|---|---|
| `*PROT` YES floors | 264 | 5 | 87.50% | 93.25c | −5.75 (0.76) | none ever qualified | 6 rows |
| NO ceilings, player props | 1,589 | 22 | 93.27% | 93.08c | +0.19 (0.65) | +0.95 (1.08) on 307 | −1.62 (1.13) on 199 |
| Standard YES player props | 521 | 24 | 92.32% | 92.75c | −0.43 (1.09) | +1.41 (1.58) on 226 | −3.87 (3.22) on 47 |
| Team totals and spreads | 402 | 20 | 91.29% | 92.51c | −1.21 (0.73) | +3.87 (2.35) on 23 | 2 rows |

- No record-based filter separates good from bad NO ceilings or floors beyond noise.
- `*PROT` YES floors at 90c+ remain the one group clearly under price, on 5 dates. That is the existing finding behind the 96c+ floor rule (CLA-178, CLA-196); this brief adds no new evidence for or against it. The standing rule stays: `*PROT` on every YES player prop, Protected Picks on every parlay, and when a ceiling rung is at its exposure cap, move to a different player rather than a tighter rung.

### 4.6 Dabble 16-leg slips

E2c. Top 16 per slate, one leg per player, 26 test slates with 16+ graded legs. Estimators: anchor price `a`, shrunk model `em`, cell rate `pc`.

| Ranking | Slates | Legs | Hits | Leg hit rate (SE) | Perfect slips |
|---|---:|---:|---:|---|---:|
| Engine `p` | 26 | 416 | 293 | 70.43% (3.19) | 0 |
| Builder `p_est` | 18 | 288 | 205 | 71.18% (4.01) | 0 |
| Minimum of available estimators | 26 | 416 | 289 | 69.47% (3.07) | 0 |
| Mean of available estimators | 26 | 416 | 288 | 69.23% (3.19) | 0 |
| Count of estimators at 0.80+, then minimum | 26 | 416 | 289 | 69.47% (3.07) | 0 |

Agreement does not improve the slip. Engine legs at 0.80+ hit 91.9% of 99 against a claimed 88.0%; with three estimators available 92.3% of 39, with two 91.7% of 60: no difference. At about 70% per leg a 16-leg slip is perfect roughly once in 300; no ranking in this list changes that.

### 4.7 Recipe E: pitcher run suppression on MLB NO-over tails

The repo ranks pitchers by how rare their runs-per-inning line is under a Bernoulli reference, with "Zen / Drama / Meltdown" shares. Its `methodology.md` is not on disk, so the exact formula is **not verified**; the twin is the same input used as-of:

`ra27 = 27 × (runs_before + 150 × league_rate) / (outs_before + 150)` per starter, from starts on earlier dates in the same season (league rate from the previous season), and `supp = league_ra27 − mean(home ra27, away ra27)` for games where both starters have 3+ earlier starts.

`followups.py`, F1: 4,367 games, 39,810 legs (`A` = absolute NO Over 12–16 runs, `R` = line-relative NO Over), baseline = CLA-086's table banded by closing total.

| Family | Low suppression: gap (SE) | Mid | High suppression | All |
|---|---|---|---|---|
| `A`, 19,905 legs | −1.11 (0.81) | −1.26 (0.78) | +0.47 (0.70) | −0.63 (0.46) |
| `R`, 19,905 legs | −0.38 (0.65) | −0.76 (0.68) | +0.20 (0.63) | −0.31 (0.39) |
| Table ≥ 0.90, 23,921 legs | −0.15 (0.61) | −0.58 (0.67) | +0.14 (0.62) | −0.19 (0.38) |

Walk-forward offset-logit (2024 fitted on 2023; 2025 on 2023–2024):

| Family | Legs | Brier table | Brier with suppression | Difference (SE) | z |
|---|---:|---:|---:|---|---:|
| `A` | 12,835 | 0.09485 | 0.09503 | +0.00018 (0.00008) | 2.2 worse |
| `R` | 12,835 | 0.07118 | 0.07128 | +0.00009 (0.00005) | 1.8 worse |
| Table ≥ 0.90 | 15,578 | 0.05848 | 0.05854 | +0.00007 (0.00004) | 1.6 worse |

The fitted slope is negative in training (−0.18 per run for 2024, −0.04 for 2025) while the tercile table points the other way: no stable sign. Suppression correlates −0.37 with the closing total, so the line already carries it. This matches CLA-121 (tails key on the gap to the main total and its price) and the null results on quick-hook, velocity and called-strike rate (CLA-168, CLA-169, CLA-165). Strikeout floors were not retested here; suppression is a runs measure.

### 4.8 The other in-scope repositories, mapped to verdicts already on file

| Repo | Idea | Why not re-run | Standing verdict |
|---|---|---|---|
| mlb-elo-demo-2025, playerElo, playerElo_2019 | Batter-versus-pitcher Elo from per-plate-appearance run expectancy | Needs season-long pitch-level Statcast; only a one-day sample is on disk (CLA-070) | Untestable here. Team-level rating anchors lost to the mid in CLA-189 |
| nba-prop-prediction-model | Last-5-game averages from `nba_api` | Thread describes simple averages only | Last-5/10/20 windows and half-lives rejected in CLA-193 and CLA-189 |
| hotstreakfront | "Heat index": last few games against season baseline | Same family | Same; December bust patterns and streak flags null in CLA-126 |
| TVRPlus | Box-score per-touch creation metric | Season-level descriptive metric | Self-created share and drive/paint twins null against asks (CLA-145, CLA-143) |
| Pitcher-Deception-Score | Release and movement deception from Statcast | Pitch-level data not on disk | Called-strike and velocity evidence rejected (CLA-165, CLA-169); umpire called-strike index null on K floors (CLA-096) |
| fatigueDetector | In-game arm-angle and extension variance | In-game signal, not pre-game; no data on disk | Quick-hook bundle null on 90%+ legs (CLA-168) |
| pinnacle-odds-benchmark, sports-betting, oddscli | Odds feeds, de-vig, backtest harness | Tooling | De-vig methods audited in CLA-188 and CLA-191 |

---

## 5. Promote / reject

| Item | Decision | Basis |
|---|---|---|
| Seed-ensemble top-3 consensus as a pick or gate | **Reject** | 51.6% over 17 seasons; no gain over the disagree set; 47.9% since the post |
| "Algorithm score" bins, or any filter that keeps historically profitable bins | **Reject** | Hindsight +1.2 to +2.2 pp, walk-forward ≤ 0 on NFL, Kalshi legs and six-sport tails; null simulation fabricates +2.0 pp |
| Consensus direction on NFL tail-total boosters | **Reject**; log `sq_sig_q` in shadow | Brier not improved; cell gaps match the noise control; top-fifth lift +1.0 pp is unconfirmed |
| Model-and-mid agreement as a 90%+ qualifier | **Reject** (already implied by `min(model, mid)`) | Every agreement cell hits its mid |
| Positive-record gate on placed legs | **Reject** | z = 2.5 on ticket rows, 0.75 on unique legs |
| Estimator agreement for Dabble top 16 | **Reject** | 69.5% against 70.4% |
| Starter run suppression on MLB NO-over tails | **Reject** | Brier worse, unstable sign |
| Using "best thread score" to prioritise discovery work | **Reject** | The score adds points for the link itself; top entry was refuted in its own thread |
| Four-part selection audit (§6.1) | **Adopt as a research and post-mortem check** (no production change) | Caught the leak pattern, the hindsight inflation and the duplicate-ticket false positive in this brief |

---

## 6. Implementable output

### 6.1 Selection audit: definitions and thresholds

Run on any proposed filter, gate, flag or "bet only when…" rule before it is quoted in a report or sent to the Bet Placer queue.

| Check | Definition | Fail threshold |
|---|---|---|
| S1 same-day shift | Recompute every rolling, ranked or cumulative feature with the target game included, rerun the test, and compare. Also compare accuracy in the first quarter of the season with the rest. | Fail if the reported result is closer to the shifted run than to the strict run, or if early-season accuracy exceeds late-season accuracy by more than 5 pp (clean run here: −1.2 pp; leaked run: +16.1 pp) |
| S2 shuffled features | Permute each feature column independently, rerun the whole pipeline including selection. | Fail if the shuffled run's selected set beats the benchmark by more than half of the claimed margin |
| S3 hindsight inflation | Apply the selection rule (a) on the full test sample and (b) on earlier dates only; simulate outcomes from the benchmark probability 400 times and apply (a). | Fail if (b) is not positive at date-clustered z ≥ 2.5, or if the claimed margin is below the simulation's 95th percentile |
| S4 duplicate legs | Collapse ticket-leg rows to unique legs before both the record and the test. | Fail if the effect loses more than half its size or falls below z = 2 on unique legs |

### 6.2 Pseudocode

```python
def selection_audit(panel, rule, price_col, date_col, leg_key, n_sim=400, seed=203):
    """panel: one row per leg with y (0/1), price_col (benchmark probability), date_col, bin features.
    rule(history_df) -> set of bins judged 'good' from history_df only."""
    uniq = panel.drop_duplicates(leg_key)                       # S4
    out = {}
    for name, df in (("rows", panel), ("unique", uniq)):
        good_all = rule(df)                                      # hindsight
        sel_wf = []
        for d in sorted(df[date_col].unique()):
            good = rule(df[df[date_col] < d])                    # walk-forward
            day = df[df[date_col] == d]
            sel_wf.append(day[day.bin.isin(good)])
        wf = concat(sel_wf)
        out[name] = {
            "gap_hindsight_pp": gap(df[df.bin.isin(good_all)], price_col),
            "gap_walk_forward_pp": gap(wf, price_col),
            "z_walk_forward": clustered_z(wf, price_col, date_col),
        }
    sims = []
    rng = default_rng(seed)
    for _ in range(n_sim):                                       # S3 null
        y_sim = rng.random(len(uniq)) < uniq[price_col]
        sims.append(gap(uniq.assign(y=y_sim)[lambda t: t.bin.isin(rule(t.assign(y=y_sim)))], price_col))
    out["null_mean_pp"], out["null_p95_pp"] = mean(sims), quantile(sims, 0.95)
    out["verdict"] = ("PASS" if out["unique"]["z_walk_forward"] >= 2.5
                      and out["unique"]["gap_hindsight_pp"] > out["null_p95_pp"] else "FAIL")
    return out
```

Executed versions of each part: S1 and S2 are the `leak` and `shuffle` modes of `nfl_seed_ensemble_wf.py`; S3 is in `real_leg_consensus_and_bins.py` (block "E2b", including the simulation); S4 is `placed_record_check.py`.

### 6.3 Shadow-output schema

One JSON line per audited rule, appended to a research file (proposed path `research/claude_architect/reports/CLA-203_scripts/selection_audit_log.jsonl`; nothing in production reads it):

| Field | Type | Meaning |
|---|---|---|
| `audit_ts` | ISO-8601 UTC | when the audit ran |
| `rule_id`, `source_brief` | string | the rule and the brief that proposed it |
| `panel`, `n_rows`, `n_unique`, `n_dates` | string, int, int, int | test panel and its size |
| `benchmark` | `ask` / `mid` / `table` | what the gap is measured against |
| `gap_hindsight_pp`, `gap_wf_pp`, `gap_wf_se_pp`, `z_wf` | float | selected-set gaps, date-clustered |
| `null_mean_pp`, `null_p95_pp` | float | calibrated-null simulation |
| `shuffle_gap_pp` | float or null | S2 result where the rule has features |
| `early_minus_late_pp` | float or null | S1 fingerprint |
| `gap_unique_pp`, `z_unique` | float | S4 result |
| `same_sign_halves` | bool | first and second half of the test dates |
| `verdict` | `PASS` / `FAIL` / `SHADOW` | per §6.1 |

One per-leg shadow column for NFL tail-total boosters only (the unconfirmed lead of §4.2): `sq_sig_q` = within-slate rank (0–1) of the ensemble signal in the leg's direction, logged beside the BP-88 booster rows with `leg_id`, `class`, `table_p`, `kalshi_ask`, `kalshi_mid`, `result`. It must not alter selection, price or stake.

### 6.4 Promotion criteria

For any rule in this family to move from shadow to a Bet Placer proposal, all of:

1. Walk-forward selected-minus-rest gap of at least +1.5 pp **against the Kalshi mid** on unique legs, date-clustered z ≥ 2.5, over at least 30 slates and 1,000 unique legs.
2. Same sign in both halves of the test dates, and in at least 4 of the 6 sports it applies to (or stated as single-sport).
3. Above the 95th percentile of the calibrated-null simulation.
4. Shuffled-feature control within ±0.5 pp of zero.
5. Paired Brier difference against the mid negative at z ≤ −2.
6. For `sq_sig_q` specifically: top fifth minus middle of at least +1.0 pp against the Kalshi mid (not the table), with the bottom fifth not also positive. One NFL season supplies about 1,350 table legs at 90%+ (about 270 in the top fifth), which puts a standard error near 1.4 pp on that difference, so one season cannot confirm it. Judge it on the 2027 and 2028 seasons together, or not at all; until then it stays a logged column.

No rule here changes Protected Picks, `*PROT` on YES player props, the exactly-16-leg Dabble slip, or the switch-player-at-cap rule.

---

## 7. Verified, not verified, and limits

**Verified in this session (ran the code, read the file):**

- The catalog section, its 62 entries, the ranking code and the brief generator (file and line references in §1).
- The thread text, the reviewer's two faults and the author's acceptance (`posts.jsonl`, id 1r21vru, `top_comments`).
- Every number in §4, from the scripts in `CLA-203_scripts/`; raw outputs are the `out_*.json` files there.

**Not verified:**

- No repository was fetched. The sports-quant feature set, XGBoost settings, season weights and bin edges are unknown; the twin tests its procedure with my own tree learner and public features. A finding that the procedure adds nothing on these features does not prove PFF grades carry no information; it shows the selection steps do not create any.
- Whether the author's fixed re-run was ever published. The thread only records the promise.
- The Bernoullis-on-the-Mound formula (its methodology file is not on disk).
- The classification of repositories in §1.3 beyond the three with saved READMEs and the threads I printed.

**Limits:**

- The tracked Kalshi panel is 21 slates in one month and has no NFL, NCAAF or MLB legs; those sports are covered only by the placed panel and the research tail tables.
- NFL booster tests compare with line-relative tables, not Kalshi tail prices.
- The placed-leg panel cannot be de-duplicated exactly (no player field).
- The `tails.jsonl` chronological blocks use first-appearance order of the cluster key; for the NCAAB and NBA sources that key is an ESPN event id, which is only approximately chronological.
- I looked at several cuts of the NFL booster signal; the +1.0 pp top-fifth figure is the most favourable of them and should be read with that in mind.
- A first inline check of the placed-leg result was refused by the shell guard (a comment line inside a quoted program); it was rerun as a script file with the same logic.

---

## 8. Files

All under `research/claude_architect/reports/CLA-203_scripts/`:

| File | Purpose |
|---|---|
| `nfl_seed_ensemble_wf.py` | Recipes A–C on NFL; argument `clean`, `leak` or `shuffle`, then the number of model slots (50). About 7 minutes per mode. Run with `python3 -I` |
| `out_nfl_clean.json`, `out_nfl_leak.json`, `out_nfl_shuffle.json` | Full result tables per mode |
| `games_clean.jsonl`, `games_leak.jsonl`, `games_shuffle.jsonl` | One row per scored game: mean of 50, top-3 mean, consensus flag, pick, score |
| `summarise_nfl.py` | Prints the compact tables used in §4.1–4.2 |
| `quick_checks.py`, `out_quick_checks_*.json` | Under-era split and the total-banded booster gate |
| `real_leg_consensus_and_bins.py`, `out_real_legs.json` | §4.3, §4.4 (tracked and placed), §4.5, §4.6 |
| `followups.py`, `out_followups.json` | §4.7 (MLB), six-sport tails, placed legs excluding `*PROT` YES. Needs pyarrow, so run without `-I` |
| `placed_record_check.py`, `out_placed_record_check.json` | Duplicate-ticket check |
| `peek_mlb.py` | Column listing for the MLB parquet files |
| `README.md` | Reuse notes, golden values and traps (the session memory folder is write-protected in this runner, so the notes live here) |
| `err_*.txt`, `log_*.txt` | Fit progress logs |
