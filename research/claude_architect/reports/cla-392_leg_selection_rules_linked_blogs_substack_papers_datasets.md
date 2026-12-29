# CLA-392 — Leg-selection rules: Linked blogs / Substack / papers / datasets

Claude Architect, worker 5. Written 2026-12-27, 9:01–9:30 PM PT.
Source heading: `research/discovery/reddit_alpha/catalog.md:705-806`, "Linked blogs / Substack / papers / datasets". It now lists 100 links (the catalog has been regenerated since CLA-204 cited lines 693–795).
Predecessors on this heading: CLA-204 (walk-forward validation) and CLA-294 (executed shadow prototype). This brief turns their results, plus the 12 pages saved after them, into **leg rules**: admission thresholds, vetoes, ranking, exposure caps and independence requirements. They cover the 100x/250x/500x/1000x Protected Kalshi combos and the Dabble 16-leg slips.

**Scope and conduct.** Only NBA, NFL, NHL, NCAAB, NCAAF and MLB were considered. This is research and spec work only. No bet was placed, no RFQ was sent or accepted, and no production file, model or daemon was touched. No SQLite database was opened. Nothing was committed or pushed. No result for any game dated **December 27, 2026 or later** was opened; see §2.2 for two saved pages that do contain such results and must be quarantined.

**What ran.** Python was refused in this runner. Every number below therefore comes from inline `jq` programs (P1–P6), and those programs are saved verbatim in `CLA-392_scripts/README.md`. The Python file `cla392_leg_rules.py` is a reference port that has **not been executed**. Stakes are in dollars, and every shadow output carries `stake_usd: 0`.

---

## 1. Summary for Blaine

The linked pages contain no new way to raise a leg's hit probability. Their useful content is four price-and-process rules, and three of them sharpen rules we already hold.

| # | Source idea (page) | Leg rule it becomes | Status | Key evidence |
|---|---|---|---|---|
| R1 | "Rank picks by edge" (CLA-204 pages: picks-chat, Lakeshore Edge) | **Dabble 16: rank by calibrated probability. Kalshi rungs: rank by price waste w, ascending. Never rank by model edge** | Keep (mid/p rank is already policy); waste ranking is the CLA-381 spec, now replayed | 16-leg slips: mid 235/240 vs edge 187/240 (t 5.5, CLA-294). Ladder replay at 5x/10x/20x: expected value per $1 at the mid was **$0.92 / $0.88 / $0.85 with waste ranking against $0.68 / $0.58 / $0.53 with mid ranking** (§4.1) |
| R2 | "No bet when the price is 10+ points better than fair" (buildwithallen) | **V10 TOO_GOOD**: if the model or a book fair value sits 10+ pp above the ask, the leg earns no credit. It may be admitted only on its mid, after a fresh re-quote | New audit rule (spec) | NCAAB legs with model − ask ≥ 10 pp: 127 legs hit **79.5%**, mid 83.5%, model 96.6%. Model Brier 0.194 against 0.164 for the mid. The model was too high in both folds. On NBA and NHL the gap never reached even 5 pp (0 of 3,723 legs) (§4.2) |
| R3 | "Kalshi edges last about 10 minutes" (buildwithallen) | **V11 QUOTE_STALE**: re-quote any leg whose quote is more than 10 minutes old at placement, and admit on min(selection mid, placement mid) | New audit rule (spec); agrees with CLA-114 and CLA-375 | Kalshi lags ESPN injury news by 10–20 min (CLA-114). Quotes 12 h+ old ran 1.5 pp short at 90–95c (CLA-375). The page reports a 10-minute median edge life on Kalshi against 51 minutes at books |
| R4 | "Team ATS record" (statmuse, Titans 2–15 ATS in 2024) | **ATS trend is display only.** No credit and no veto on spread, alt-spread or total legs | Rejected as a rule | NFL 1999–2026, as-of season records: hot teams covered 48.0% (1,035), cold teams 52.5% (948), z −2.0. That is mild reversion on coin-flip lines, not a trend. The 17-point tails are flat across buckets: miss by 17+ is 10.2% / 10.7% / 10.5% (§4.4) |
| R5 | "Promote at a 55% close-beat rate over 60 bets" (manometer) | **Keep our bar**: forward t ≥ 3.0 on hit-minus-mid, never on CLV | Process rule | A 55%-of-60 bar promotes a zero-edge strategy **26%** of the time; t ≥ 3 does so 0.13% of the time. Our CLV pipeline is biased (CLA-098). The page also retired a strategy that kept +5.3% CLV and still lost 14.7% (§4.5) |
| R6 | NFL wind (CLA-204 pages) | Unchanged CLA-086 rule: windy (15+ mph) blocks YES Over floors and prefers NO Over ceilings at K ≥ 17.5 | Owned by CLA-086; shadow until a forecast feed exists | Replicated three times (CLA-086, CLA-204, CLA-294) |
| R7 | Win-rate claims (baseballpredictions.net and future pages) | **Claim intake**: a claim gets a market-baseline z-score before any brief is spent on it | Process rule (CLA-294 stage D2) | "62.1% at 58%+" is the closing favourite (62.4%, z −0.29) |

**Three takeaways.**

1. **Dabble and Kalshi need different ranking keys, and neither key is "edge".** A Dabble slip is a fixed count of 16, so the most accurate slip takes the 16 highest calibrated probabilities. A Kalshi rung is a fixed *multiple*, so the slip that most often wins at that multiple takes the legs with the least price waste. Ranking a Kalshi rung by mid fills it with 95–97c legs priced 1–2c over fair, and those cost about a quarter to a third of the ticket's value (§4.1).
2. **Two new audit gates, both about stale prices.** V10 (too good) and V11 (stale quote) restate in our terms what the one serious build log on this heading found: on Kalshi, a price that looks generous is usually old.
3. **Capacity still binds, not leg selection.** On the tracked NBA and NHL panel, no date reached even 30x under a three-per-game cap, and that panel even includes player NO ceilings, which we cannot use. The compliant pool is smaller still (CLA-377: ln 6.08 at three legs per game, so only 100x was buildable; Dec 27 pool about 3x per CLA-375). **The rule is to build only the rungs the compliant pool reaches, and to report the others as `CAPACITY_FAIL` rather than fill them with weaker legs.**

Nothing here is promoted. No live behaviour changes until you say yes.

---

## 2. The heading's pages: what is there now

### 2.1 Inventory

41 linked pages are saved under `research/discovery/reddit_alpha/raw/links/`. CLA-204 read 14 and CLA-294 read 15 more. **Twelve were saved at 7:54–7:55 PM PT on Dec 27, after both briefs**, and are new here. A helper agent read them, treating the page text as data only.

| Page (catalog line) | What it is | Verdict | Content used |
|---|---|---|---|
| buildwithallen, "+EV sports betting app" (743) | An 8-week paper/shadow log of a +EV system across NHL, NBA and NCAAB, 9 books plus Kalshi and Polymarket | **LEG_CLAIM** | Pinnacle power-devig anchor; fallback to the median of 4+ separately devigged books; no bet if Pinnacle and the consensus differ by 5+ pts; edge ≥ 3 pts after fees (fee c·p·(1−p)); no bet if the price is 10+ pts better than fair; no bet if the price moved twice in 10 min; quarter Kelly with a 0.5% props cap; a model gets weight only after beating the anchor on CLV over 300 replay bets (all six ridge models failed); 157 straight bets +0.6% ROI; **Kalshi 42 bets at −1.9 pts CLV** (stale anchor on injury news); **edge half-life 10 min on Kalshi against 51 at books**; Kalshi NHL props 155 bets at −3.2% ROI |
| manometer.bet/agents (735) | Scorecard of 35 strategies graded by median CLV against the no-vig Pinnacle close | **LEG_CLAIM** | Promotion ladder: paper, then 100+ proposals over 30+ days, then 55% close-beat or +1.5% mean CLV over 60+ proposals. In-scope rows: basketball favourites 1,338 bets +5.6% yield; ice hockey favourites 349 bets +8.0%. A strategy at prices of 2.70+ kept +5.3% CLV but yielded −14.7% over 184 bets and was retired |
| manometer-agent GitHub (catalog line 637) | README of a Chrome bet-placing extension: "no odds model, no signal source" | NONE | Signed-proposal checks; a bet that cannot be confirmed is logged "uncertain, never as placed". This matches our post-placement fill verification |
| statmuse "Titans ATS 2024" (734) | One team's game-by-game ATS table | LEG_CLAIM (weak) | 2–15 ATS, 0 pushes; 0–5 as favourite; 0–8 at home |
| jacobrichey/playerElo (636) | MLB batter and pitcher Elo built on RE24 (2019) | METHOD | Elo constants; betting use listed as future work. MLB is out of season |
| hyhy.app (732) | Fair-value tool for Kalshi 15-minute crypto markets | Out of scope | None |
| feverbaseball ×3 (736–738) | MLB prospect and card site, one night's RE24 values, an All-Star scorecard | NONE | No umpire-zone or betting content |
| NBA.com (742) | Home page with a live scoreboard | NONE, **holdout-contaminated** | None |
| out.Im (733) | Wrong page (an AI-news index) | NONE | None |
| 538 MLB predictions (731) | Redirected to an ABC News page behind a captcha | NONE | CLA-294 used the archive copy |

Three catalog links in this block were never saved (`v.redd.it/dxnvp3lxjmdh1` and the two formulabot pages). The pages below line 743 (Medium, Fangraphs, Substack, Kaggle, kodoanalytics and others) have no saved copy. Across the three briefs, no saved page reports a hit rate for legs priced 85% or higher.

### 2.2 Holdout trap (act on this)

The helper found **December 27, 2026 game results** in two saved pages: the NBA.com scrape (`link_f3f3de7e0295.md`, around line 358) and the statmuse sidebar (`link_fbe4e6634a7d.md`, lines 224–240). The helper stopped reading at that point, and I did not open either region. Any future brief that reads `raw/links/` wholesale would break the Backtest 05 seal. **Rule: treat these two files as `HOLDOUT_CONTAMINATED`. A research worker must not read them until the holdout is released.** The harvester (`harvest_reddit_alpha.py`) scrapes live pages, so any later scrape of a scoreboard-style page will carry the same risk.

---

## 3. Data and method

| Panel | Source extract (read-only) | Rows | Dates | Use |
|---|---|---|---|---|
| Tracked Kalshi legs | `CLA-294_scripts/b_ranked_bt.jsonl` | 8,493 (NBA 3,587; NCAAB 4,287; NHL 619) | Dec 8–26 | Ladder replay (P2), waste calibration (P3), too-good buckets (P4), capacity (P5) |
| NFL games | `CLA-073_scripts/nfl.jsonl` → `CLA-392_scripts/nfl_ats_asof.jsonl` | 7,504 games, 15,008 team-games | 1999–2026 (before Dec 27) | ATS trend (P1) |
| Dec 27 candidates and shadow slip | `CLA-294_scripts/shadow_legs_2026-12-27.jsonl`, `slip16_2026-12-27.json` | 1,310 quotes | Dec 27 pre-game; **no results** | Worked examples only |

- **Leg probability (anchor).** The Kalshi mid, (bid + ask)/2, on a quote no wider than 3c (tier 1) or 5c (tier 2). CLA-381 showed this is calibrated from 85c to 98c in both folds.
- **Waste.** `w = ln(ask / p) / ln(1 / ask)`, where p is the leg probability (CLA-374). If every leg is fair at p, a ticket at posted multiple M wins with probability M^−(1 + w̄), where w̄ is the log-multiple-weighted mean waste. It returns M^−w̄ dollars per $1 staked.
- **Walk-forward.** None of the ranking rules has a fitted parameter, so every slate is out of sample. Thresholds come from earlier briefs (CLA-125, CLA-204, CLA-296, CLA-374, CLA-381), all fitted on earlier dates. Calibration cuts are split into fold A (Dec 8–16) and fold B (Dec 17–26). The ATS features use only earlier games of the same season. The ATS results are split by era (1999–2012 and 2013–2026).
- **Errors.** Leg panels use date-cluster sandwich SEs, √(Σ_d S_d²)/N. ATS cells use binomial SEs; the two rows of one game are anti-correlated, and in the hot and cold cells, both teams appear in about 6% of games (1,035 rows over 981 games; 948 over 898).
- **Metrics.** Hit rate; Δ = hit − mid in pp; Brier score; n; and, for tickets, expected misses, P(clean) and expected value per $1 at the mid.

---

## 4. Results

### 4.1 R1 — Ranking objective: Dabble versus Kalshi rungs (P2, P3)

**Why the two products need different keys.**

- **Dabble** pays a fixed schedule for 16 of 16. With the count fixed, P(16/16) = Π p is largest when the 16 legs have the highest calibrated p, subject to the caps. Price waste is irrelevant because Dabble does not pay at Kalshi asks.
- **Kalshi** pays the posted multiple M = Π(1/ask). The builder needs Σ ln(1/ask) ≥ ln M and wants to maximise Σ ln p. Each leg contributes ln(1/p) of "death" per ln(1/ask) of multiple, and that ratio is exactly **1 + w**. Sorting by w ascending is therefore the greedy solution to the knapsack. Ranking by p instead buys safety at the price of more legs, and the extra legs carry more waste.

**Replay.** Tracked NBA and NHL legs with tight quotes (width ≤ 3c, mid 85–97.9c), at most 3 legs per game, each date's pool ranked four ways and filled greedily to the target. These pools are nearly all player props, many of them NO ceilings that our live tickets ban. This is a test of the ranking rule, not a replay of compliant tickets.

No date reached 100x, 250x, 500x or 1000x under the game cap; the best was ln M = 3.35 (about 28x, Dec 12). So the comparison uses 5x, 10x and 20x targets:

| Target | Rule | Tickets built (of 14 dates) | Legs | Mean mid | Mean w | Expected misses (mid) | Actual misses | Clean tickets / expected | Expected value per $1 at mid |
|---|---|---|---|---|---|---|---|---|---|
| 5x | **waste** | 9 | 139 | 0.892 | 0.052 | 14.75 | 14 | 3 / 1.59 | **$0.918** |
| 5x | edge | 9 | 145 | 0.893 | 0.083 | 15.33 | 18 | 0 / 1.48 | $0.873 |
| 5x | mid | 6 | 249 | 0.950 | 0.315 | 11.87 | 13 | 1 / 0.79 | $0.684 |
| 5x | model | 6 | 248 | 0.950 | 0.334 | 11.96 | 14 | 1 / 0.78 | $0.667 |
| 10x | **waste** | 9 | 204 | 0.895 | 0.054 | 21.05 | 17 | 1 / 0.76 | **$0.882** |
| 10x | edge | 9 | 213 | 0.897 | 0.088 | 21.72 | 22 | 0 / 0.70 | $0.817 |
| 10x | mid | 3 | 170 | 0.951 | 0.317 | 8.36 | 11 | 0 / 0.17 | $0.585 |
| 20x | **waste** | 7 | 206 | 0.895 | 0.057 | 21.12 | 19 | 0 / 0.29 | **$0.845** |
| 20x | edge | 6 | 184 | 0.896 | 0.095 | 18.82 | 19 | 0 / 0.22 | $0.758 |
| 20x | mid | 2 | 129 | 0.945 | 0.306 | 7.10 | 10 | 0 / 0.05 | $0.527 |

Paired by date (dates where both the waste and mid rules built):

| Target | Dates | Waste: value per $1 | Mid: value per $1 | Difference (SD) | Waste: actual − expected misses | Mid: actual − expected misses |
|---|---|---|---|---|---|---|
| 5x | 6 | 0.920 | 0.684 | +0.236 (0.085) | +4.20 on 89 legs | +1.13 on 249 legs |
| 10x | 3 | 0.895 | 0.584 | +0.310 (0.063) | +1.06 on 59 legs | +2.64 on 170 legs |
| 20x | 2 | 0.853 | 0.527 | +0.326 (0.081) | −0.98 on 57 legs | +2.90 on 129 legs |

How to read this:

- **The value gap is arithmetic, and it holds only if the mids are calibrated.** Both rules are scored at the mid, so the difference is Π(mid/ask): it measures how many cents over the mid each rule paid. Rank by mid and the ticket fills with 96–97c legs whose asks sit 1c above a half-cent mid, where w is about 0.3. On realised outcomes, the waste rule went 4 clean tickets out of 25 built against 2.64 expected. The mid rule went 1 out of 11 against 1.01. The edge rule went 0 out of 24 against 2.40. None of these counts can be tested on its own.
- **The edge rule does not substitute for the waste rule.** Both choose 85–90c legs. The edge rule went 59 misses against 55.87 expected over 542 legs, and the waste rule 50 against 56.92 over 549. The legs carry the same price, so the difference is which legs were taken, and the model's edge picked the worse ones.
- **The calibration check that the waste rule depends on (P3).** The mid is calibrated on low-waste legs and high-waste legs both:

| Waste bucket | Fold A n, Δ (SE) | Fold B n, Δ (SE) | Pooled hit / ask | Realised waste ln(ask/hit)/ln(1/ask) |
|---|---|---|---|---|
| w ≤ 0.10 | 579, −1.5 (0.7) | 689, +1.0 (1.0) | 90.9% / 91.5c | **0.08** |
| 0.10–0.20 | 556, −0.0 (0.7) | 597, +1.5 (0.7) | 92.9% / 93.1c | 0.02 |
| 0.20–0.35 | 275, +1.8 (1.9) | 305, +0.2 (1.4) | 95.2% / 95.4c | 0.05 |
| **w > 0.35** | 94, −6.8 (3.3) | 138, −0.3 (1.6) | 93.1% / 97.4c | **1.7** |

The bottom row is the cost. Legs with w > 0.35 (mostly 97–98c asks over 95–96c mids) hit 93.1% while paying 97.4c, so in effect they cost 1.7 times their own multiple. That backs V7 (the waste cap) and V6 (the 98c+ band), and it is why a 1000x rung built from "safe" 97c legs is the worst ladder we can build.

**Rule R1.**
- Dabble: rank by calibrated p (builder `cal_p`, or the Kalshi mid where a tight twin exists).
- Kalshi rungs: rank by w ascending, with ties going to the higher p.
- Neither product ranks by model edge, `cal_p − ask`, or any page's "value" score.

### 4.2 R2 — "Too good to be true" (P4)

buildwithallen's gate refuses any price 10+ pts better than fair. In our panels, "fair" from the model maps to `cal_p − ask`:

| Sport | Model − ask | Legs | Dates | Hit | Mid | Model | Brier, mid | Brier, model |
|---|---|---|---|---|---|---|---|---|
| NCAAB | ≥ 10 pp | 127 | 14 | **79.5%** | 83.5% | 96.6% | 0.1635 | 0.1940 |
| NCAAB | 5–10 pp | 451 | 14 | 86.0% | 87.6% | 95.5% | 0.1187 | 0.1278 |
| NCAAB | 0–5 pp | 1,037 | 14 | 94.0% | 92.4% | 95.5% | 0.0557 | 0.0556 |
| NCAAB | < 0 | 2,477 | 14 | 94.6% | 94.7% | 89.8% | 0.0500 | 0.0557 |
| NBA | 0–5 pp | 485 | 13 | 90.3% | 89.5% | 90.6% | 0.0873 | 0.0872 |
| NBA | < 0 | 2,742 | 13 | 92.4% | 92.5% | 92.9% | 0.0693 | 0.0693 |
| NHL | 0–5 pp | 318 | 10 | 90.6% | 89.4% | 91.0% | 0.0841 | 0.0842 |
| NHL | < 0 | 178 | 10 | 94.4% | 92.2% | 92.7% | 0.0539 | 0.0539 |

NCAAB ≥ 10 pp by fold: A 78 legs, 75.6% hit against an 83.5% mid; B 49 legs, 85.7% against 83.6%. The model sat 13 pp above the outcome in both folds. The mid sat about 4 pp high in one fold and about 2 pp low in the other.

- **The model is never the probability when it is far from the market.** Within 5 pp it agrees with the mid. Beyond 5 pp it is badly too high, by 9.5 pp in the 5–10 bucket and 17 pp in the 10+ bucket.
- **On the live sports (NBA and NHL) the gate never fires.** None of 3,723 tight legs had a model 5 pp above the ask. This is the same inertness CLA-294 found for its alert labels.
- **Rule V10** is therefore a cheap safety gate, not a selector. It earns no credit. It forces a fresh re-quote, and the leg is admitted only on its mid. Its live value is the case it exists for: a book fair value or model jumps because of news (an injury), while the Kalshi quote has not moved yet, or has moved and is about to be pulled.

### 4.3 R3 — Quote age (cited, not re-measured)

| Evidence | Source |
|---|---|
| Kalshi edges have a 10-minute median life, against 51 minutes at books. The author's Kalshi CLV was −1.9 pts, which he blamed on an anchor that went stale on injury news | buildwithallen (§2.1) |
| Kalshi lags ESPN injury news by 10–20 minutes | CLA-114 |
| Quotes 12 h+ old run 1.5 pp short at 90–95c; admit on min(selection, late) mid | CLA-375 |
| Early placement is safe once audited; every pre-bet audit BLOCK fired | CLA-373 |

**Rule V11:** at placement, any leg whose quote is more than 600 s old is re-quoted. The admitted probability is min(selection mid, placement mid). If the re-quote widens past 5c or moves the mid 2c or more, the leg goes back through every veto. Placing early stays the default, and this rule governs only the final quote check.

### 4.4 R4 — Team ATS trend (statmuse) (P1)

The page is one team-season, 2–15 against the spread. The testable version: does a team's season-to-date ATS record predict its next cover? Every row uses only earlier games of the same season, and needs 6+ graded prior games.

| Era | Bucket (prior ATS) | Team-games | Cover | SE | Mean residual (pts) | Beat by 14+ | Miss by 14+ |
|---|---|---|---|---|---|---|---|
| 1999–2012 | cold (≤ 33%) | 467 | 53.7% | 2.3 | −0.10 | 13.9% | 16.1% |
| 1999–2012 | middle | 3,524 | 49.7% | 0.8 | 0.00 | 16.1% | 15.9% |
| 1999–2012 | hot (≥ 67%) | 553 | 48.1% | 2.1 | −0.18 | 15.2% | 15.0% |
| 2013–2026 | cold | 481 | 51.4% | 2.3 | −0.19 | 11.0% | 14.3% |
| 2013–2026 | middle | 3,739 | 50.0% | 0.8 | +0.11 | 13.9% | 13.2% |
| 2013–2026 | hot | 482 | 47.9% | 2.3 | −0.59 | 12.2% | 13.7% |

Pooled: hot 48.0% (1,035), cold 52.5% (948), a difference of −4.5 pp (SE 2.3, z −2.0). The sign is the same in both eras. At 17 points, the tail that matters for alt-spread boosters (about 89–90% legs):

| Bucket | Beat the spread by 17+ | Miss the spread by 17+ |
|---|---|---|
| cold | 9.1% | 10.5% |
| middle | 10.8% | 10.7% |
| hot | 10.0% | 10.2% |

Streaks of 4+ straight covers went 50.1% and 48.0% by era. Streaks of 4+ straight non-covers went 52.9% and 51.6%. Every streak cell is within 1.1 SE of 50%.

- The only signal is weak reversion at the coin-flip line: fading the hot ATS team. It does not reach the bar, it is in the opposite direction to the page's implied "bad team keeps failing", and it has no bearing on an 85%+ leg.
- **The tails do not move.** A NO leg on "team beats the spread by 17+" hits 89–91% in every bucket. **Rule: ATS record is display only. It is never a veto, a credit or a booster selector.** The same applies by extension to NCAAF and NBA ATS trend pages; they were not tested here.

### 4.5 R5 — Promotion bar: CLV close-beat versus t ≥ 3 (P6)

manometer promotes a strategy to live at a 55% close-beat rate over 60+ proposals. Binomial check against a strategy with no edge (true beat rate 50%):

| n | 55% bar: needs | P(promote a zero-edge strategy) | Power if the true rate is 53% / 55% | t ≥ 3 bar: needs | P(promote zero edge) | Power if 55% |
|---|---|---|---|---|---|---|
| 60 | 33 | **25.9%** | 42.9% / 55.3% | 42 | 0.13% | 1.3% |
| 100 | 56 | 13.6% | 30.9% / 46.1% | 65 | 0.18% | 2.7% |
| 300 | 165 | 4.7% | 26.3% / 52.4% | 176 | 0.16% | 11.1% |

- With 35 strategies on its board, a 55%-of-60 bar would promote about nine zero-edge strategies by luck.
- The page's own lesson (a strategy at long prices that kept +5.3% CLV and still lost 14.7%) is the reason we score on **hit − mid**, not CLV. CLV here also comes from a pipeline known to be biased (CLA-098).
- Sample sizes our bar needs at a 90c leg (SE per leg 0.30, t 3 plus 80% power): a +2 pp true residual needs about **3,300 legs**, +5 pp about 530 and +7.8 pp (the tail-total NO lead) about 270. These are the honest wait times behind every shadow lead in §9.

**Rule:** keep forward t ≥ 3.0 on hit-minus-mid, with one untouched holdout. Do not adopt a CLV or close-beat promotion bar.

### 4.6 Capacity (P5, and cited)

Taking the tracked NBA and NHL panel's legs that a live ticket could use (no NO props; YES props only at 96c+, standing in for their `*PROT` twins), each date had 1–8 eligible legs, with a best multiple of 1.0x–1.3x. The panel has no NBA or NHL game lines, so it cannot measure booster capacity; CLA-377 did that on the real pool (ln 6.08 at ≤ 3 legs per game, so only the 100x rung was buildable). The Dec 27 candidate file holds only player props: 394 NO ceilings (banned) and 183 standard YES props, Five of those standard YES props sit at a 96c+ mid. After routing, 2 pass the waste cap (w 0.34) and 3 fail it (w 0.76).

**Rule:** a rung is built only if the admitted, capped pool reaches it (`CAPACITY_FAIL` otherwise). Nobody relaxes a veto or a cap to reach a rung.

---

## 5. The rules (v1 spec)

### 5.1 Feature definitions

| Field | Definition | Use |
|---|---|---|
| `sport` | One of `nba`, `nfl`, `nhl`, `ncaab`, `ncaaf`, `mlb` | V0 |
| `cls` | `PROT_YES` (series ends `PROT`, side yes), `STD_YES` (player prop, yes, standard series), `NO_CEIL` (player prop, no), `LINE_YES` / `LINE_NO` (series ends `TOTAL`, `TEAMTOTAL`, `SPREAD` or `GAME`). Use a suffix test, never a substring test | V1, V3, V4 |
| `width_c` | round(100 × (ask − bid)) | Tier 1 ≤ 3, tier 2 4–5, V5 > 5 |
| `p_card` | (bid + ask)/2 on a quote with `width_c ≤ 5`, rounded to 4 dp | The only leg probability (Kalshi) |
| `p_dabble` | Builder `cal_p` for the Dabble leg; the Kalshi `p_card` of its twin when a tight twin exists | Dabble ranking |
| `w` | ln(ask / p_card) / ln(1 / ask), rounded to 4 dp | V7, Kalshi ranking |
| `w_max` | 0.35 for `PROT_YES` with p_card ≥ 0.96 and for `tail_no`; 0.20 otherwise | V7 |
| `tail_no` | Side no, series ends `TOTAL` or `TEAMTOTAL`, sport in NBA/NHL/NFL/NCAAF | Booster cap; shadow lead |
| `model_gap`, `book_gap` | model_p − ask, book_fair_p − ask (book fair: power devig; the median of 4+ books if Pinnacle is absent) | V10 at ≥ 0.10 |
| `quote_age_s` | Placement time − quote time | V11 at > 600 |
| `entity` | Player key for props; game id plus series for lines | Caps |
| `ats_bucket` | hot / middle / cold from the as-of season ATS record (6+ games) | Display only |
| `nfl_wind15` | Forecast kickoff wind 15+ mph for an outdoor game, stamped 3+ h before kickoff | CLA-086 flags (shadow) |

### 5.2 Vetoes (pre-bet audit BLOCK), evaluated in order

| Code | Condition | Origin |
|---|---|---|
| V0 SPORT | sport outside the core six | Standing order |
| V1 NO_CEIL | player prop, side no | Standing order |
| V2 NCAAB_LIVE | NCAAB leg on a live Kalshi ticket, unless Blaine passes `--include-ncaab` himself | Standing order |
| V3 PROT_REQUIRED | YES player prop not on its `*PROT` twin: re-route, then re-evaluate; BLOCK if no twin exists | Standing order |
| V4 PROT_UNDER_96 | `PROT_YES` with p_card < 0.96 | CLA-296, CLA-359, CLA-381 |
| V5 WIDE | width > 5c, or a one-sided quote | CLA-125, CLA-381 |
| V6 BAND | p_card < 0.85 for props or < 0.80 for lines, or p_card ≥ 0.98 | CLA-374, CLA-381 |
| V7 PRICE_WASTE | w > w_max | CLA-381; §4.1 (w > 0.35 realises 1.7) |
| V8 STARTED | game started at quote or placement time | CLA-073 |
| V9 NHL_GOALIE | NHL leg before goalies are confirmed (about 2:30 PM PT) | Standing order |
| **V10 TOO_GOOD** | model_gap ≥ 0.10 or book_gap ≥ 0.10, with no re-quote since the flag | **New here (§4.2)** |
| **V11 QUOTE_STALE** | quote_age_s > 600 at placement | **New here (§4.3)** |
| V12 DUPLICATE | exact leg id already on a ticket of this wave beyond the wave cap | CLA-293 |

### 5.3 Ranking

- **Kalshi rungs:** sort the admitted legs by `w` ascending, then `p_card` descending, then `leg_id`.
- **Dabble 16:** sort by `p_dabble` descending, then `leg_id`.
- In both products, these earn **nothing**: model edge, `cal_p − ask`, ATS record, "value" grades, traffic lights, CLV history.

### 5.4 Exposure caps and independence

| Cap | Kalshi ticket | Dabble slip | Evidence |
|---|---|---|---|
| Legs per player | 1 (one stat, one rung) | 1 | Same-entity double misses 3.8x (CLA-362) |
| **Safer rung capped** | Switch to a different player; never drop to the tighter rung of the same player | Same | Standing order; CLA-306 |
| Legs per game | 3 | 1, then 2, then 3 only when the slate is too small (cap ladder) | Cross-game correlation about 0 (CLA-087); CLA-294 cap ladder |
| Game-line legs per game | 2; never two rungs of one line; no team-total YES with a game-total NO in the same game | 2 | Line correlation 0.10–0.17 (CLA-374) |
| Tail-total NO boosters | ≤ 4 per ticket, each from a different game | n/a | CLA-357 |
| Anti-aligned same-game pairs | Veto (for example a team-total YES floor with an opponent-total NO ceiling that needs the same game script) | Veto | CLA-380 |
| Same leg across tickets of one wave | ≤ 2 tickets | n/a | CLA-293 |
| Same player across all waves on a slate | ≤ 3 tickets | n/a | Diversification |

Independence requirement: every pair of legs on one ticket must come from different players, and from different games or a measured same-game pair class that is independent at the mid (CLA-348: same-game NBA player legs are independent).

### 5.5 Ladder recipes (100x / 250x / 500x / 1000x)

| Rung | ln M (= expected misses at fair) | Target legs (85–93c core) | Max w̄ | Build only if |
|---|---|---|---|---|
| 100x | 4.61 | 35–45 | 0.15 | Admitted capped pool reaches ln M ≥ 4.61 |
| 250x | 5.52 | 42–55 | 0.13 | Same at 5.52, and the 100x rung was built |
| 500x | 6.21 | 48–62 | 0.12 | Same at 6.21 |
| 1000x | 6.91 | 53–70 | 0.10 | Same at 6.91 |

Protected Picks stays on every ticket. Every YES player prop is a `*PROT` leg at 96c+ with w ≤ 0.35. Boosters are tail-total NO legs on independent games. Nested supersets are allowed only if every cap still holds; otherwise vary the players between rungs.

### 5.6 Dabble 16

1. Exactly 16 legs from the core six sports, and the slip status must be `OK`. A `SHORT_SLATE` is reported, never padded.
2. Rank by `p_dabble`. NHL legs only after the goalie reports (about 2:30 PM PT).
3. One leg per player; the game cap ladder runs 1 → 2 → 3.
4. Show P(16/16) = Π p and P(≥ 15/16). Blaine places the slip.

---

## 6. Worked examples (Dec 27 pre-game quotes; no results opened)

**A. The Dabble-style slip is not a Kalshi ticket.** CLA-294's Dec 27 mid-ranked slip had 16 legs, mean mid 95.97%, and P(16/16) = 0.517 if the legs are independent. As a Dabble ranking it is the accurate choice. Run through the Kalshi vetoes:
- 13 of the 16 are player NO ceilings, so V1 blocks them.
- Dylan Harper assists 2+ YES (ask 0.98, bid 0.95, mid 0.965): w = ln(0.98/0.965)/ln(1/0.98) = 0.0154/0.0202 = **0.763**. V3 re-routes it to the `*PROT` twin, and V7 then blocks it even at the 0.35 cap. The 2.0% it adds to the multiple costs about 3.5% of P(clean).
- Donovan Mitchell assists 2+ YES (0.96 / 0.95, mid 0.955): w = 0.0052/0.0408 = **0.128**. Its price passes, but V3 requires the `*PROT` twin and V4 requires that twin at 96c+. A 95.5c standard mid means the twin is likely under 96c, so it is probably blocked.
- Tristan da Silva threes 1+ YES (0.94, mid 0.935): the twin is under 96c, so V4 blocks it.

**B. Switch player, not rung.** Harper rebounds 2+ YES (0.97 / 0.95, mid 0.96): w = 0.0104/0.0305 = **0.340**. On its `*PROT` twin at 96c+ it is under the 0.35 cap, so it is admissible. The player cap allows one Harper leg, and the reb 2+ leg (w 0.34) beats ast 2+ (w 0.76). If Harper reb 2+ then hits the wave cap (two tickets), the next candidate is a **different player** at the same safe rung, for example LAC B. Miller rebounds 2+ (also 0.97 / 0.95, w 0.34). It is never Harper rebounds 3+.

**C. Capacity fail is the correct output.** The Dec 27 candidate file has no lines, and only 2 STD_YES legs at a 96c+ mid pass the waste cap after routing, which is ln M of about 0.06 (1.06x). The 100x rung returns `CAPACITY_FAIL`. The correct report is "100x not buildable from the compliant pool". It is not a ticket padded with sub-96c `*PROT` legs (V4: −4.1 pp on 449 placed legs) or with 98c fillers (V6).

**D. Too good to be true.** A synthetic NBA case for the live gate: a `*PROT` points floor at ask 0.86 with a book power-devig fair value of 0.97, just after a teammate is ruled out. book_gap = 0.11, so V10 fires. The leg is re-quoted. If the Kalshi mid has moved to 0.96 (ask 0.97), it is re-evaluated at p 0.96: V4 passes, and w = ln(0.97/0.96)/ln(1/0.97) = 0.34, which passes at the 0.35 cap. If the quote has been pulled or widened past 5c, V5 blocks it. In no case is the leg admitted at 0.97 against an 0.86 ask.

**E. NFL alt-spread with a cold ATS team.** A NO leg on "Team X wins by 17+ more than the closing spread". The leg hits about 89–90% whether Team X is 2–8 ATS or 8–2 (§4.4). ATS adds nothing, and the leg's probability stays its tight mid. If it is windy, the CLA-086 total flags apply to totals, not to spreads.

**F. Ticket economics in dollars.** A 100x rung built at w̄ 0.05 (the waste-ranked core) returns 100^−0.05 = $0.79 per $1 at fair mids, which is **$3.97 on a $5 ticket**. The same 100x built at w̄ 0.31 (mid-ranked 96–97c legs) returns 100^−0.31 = $0.24 per $1, which is **$1.20 on $5**. Both are below the stake. The rules decide how much of the posted multiple we keep; only calibrated legs that hit above their mid make a rung positive, and no page in this heading supplies one.

---

## 7. Shadow-output schemas

### 7.1 Leg row — `cla392.leg.v1`

```json
{"schema":"cla392.leg.v1","shadow_only":true,"stake_usd":0,"slate":"2026-12-28","ts_eval":"2026-12-28T19:05:00Z",
 "sport":"nba","game":"26DEC28XXXYYY","ticker":"KXNBAREBPROT-...","side":"yes","leg_id":"KXNBAREBPROT-...:yes",
 "cls":"PROT_YES","entity":"playerkey","bid":0.95,"ask":0.97,"width_c":2,"quote_tier":1,"p_card":0.96,"p_src":"kalshi_mid",
 "w":0.34,"w_max":0.35,"model_p":0.958,"model_gap":-0.012,"book_fair_p":null,"book_gap":null,
 "quote_ts":"2026-12-28T18:58:00Z","quote_age_s":420,"tip_ts":"2026-12-29T00:30:00Z",
 "ats_bucket":null,"nfl_wind15":null,"tail_no":false,
 "vetoes":[],"flags":[],"admit":true,"rank_kalshi":[0.34,-0.96],"rank_dabble":-0.96,
 "consumers":{"parlay_builder":"rank_and_veto","dabble16":"rank","prebet_audit":"block_on_veto"},
 "result":null,"graded_ts":null}
```

### 7.2 Ticket row — `cla392.ticket.v1`

`rung`, `status` (`OK`, `CAPACITY_FAIL`, `WASTE_FAIL`), `n_legs`, `fair_multiple` (Π 1/ask), `posted_multiple` (from the RFQ, null in shadow), `w_bar`, `p_clean_mid`, `p_le1_miss_mid`, `exp_misses_mid`, `value_per_usd_mid`, `stake_usd` (0 in shadow; Blaine's dollar stake if ever live), `protected_picks: true`, `caps` (the §5.4 values), `cap_breaches`, `veto_counts` (V0–V12), `flags` (`TOO_GOOD`, `QUOTE_STALE`, `TAIL_NO_BOOST`), `legs`.

### 7.3 Dabble row — `cla392.dabble16.v1`

`status` (`OK` or `SHORT_SLATE`), `n` (16 or 0), `cap_used`, `p_all16`, `p_ge15`, `legs`, `stake_usd: 0`.

### 7.4 Claim row

As `cla294.linked_claims.claim.v1`. Three new rows for this brief: C13 (buildwithallen gates: `PROCESS_ADOPTED_AS_V10_V11`), C14 (manometer bar: `REJECTED_BAR_TOO_LOOSE`), C15 (statmuse ATS: `NULL_AT_TAILS`).

---

## 8. Pseudocode

The reference port is `CLA-392_scripts/cla392_leg_rules.py` (not executed).

```
evaluate(leg, live=True, now):
  v = []
  if sport not in CORE6:                          v += V0
  if prop and side == no:                         v += V1
  if live and sport == ncaab:                     v += V2
  if prop and side == yes and not PROT:           v += V3   # caller re-routes to the twin, re-evaluates
  p = mid if bid and ask and width <= 5c else None;   if p is None: v += V5
  if PROT_YES and p < 0.96:                       v += V4
  if p < (0.80 if line else 0.85) or p >= 0.98:   v += V6
  w = ln(ask/p) / ln(1/ask)
  if w > (0.35 if (PROT_YES and p >= .96) or tail_no else 0.20): v += V7
  if started:                                     v += V8
  if nhl and not goalies_confirmed:               v += V9
  if (model_p - ask >= .10 or book_fair - ask >= .10) and not requoted: v += V10
  if now - quote_ts > 600:                        v += V11
  if duplicate beyond wave cap:                   v += V12
  return admit = (v == []), key_kalshi = (w, -p), key_dabble = -p

build_rung(M):
  for leg in admitted sorted by key_kalshi:
      if lnM >= ln M: break
      if caps_ok(ticket + leg): ticket += leg; lnM += ln(1/ask)
  if lnM < ln M: return CAPACITY_FAIL
  if mean(w) > wbar_max[M]: return WASTE_FAIL
  return ticket (Protected Picks on)

dabble16():
  for cap in 1, 2, 3:
      slip = first 16 legs by key_dabble passing caps(cap)
      if len(slip) == 16: return slip
  return SHORT_SLATE
```

---

## 9. Pre-bet and post-mortem audit

**Pre-bet (per ticket, immutable snapshot):**
- Print every leg's `p_card`, `w`, `vetoes` and `flags`.
- BLOCK on any veto.
- Print `fair_multiple`, `w_bar`, `p_clean_mid`, `p_le1_miss_mid` and the dollar `value_per_usd_mid × stake`.
- Confirm `protected_picks: true` and zero `STD_YES` legs.
- Re-run V11 at the moment of placement.
- Never skip the audit.

**Post-mortem (after the holdout is released, per slate):**
1. Fill `result`.
2. Per class (`PROT_YES_96`, `LINE`, `TAIL_NO`), cumulate Δ = hit − p_card with a date-clustered CUSUM, alarming at −2 SE.
3. Count V10 and V11 fires and grade the re-quoted legs against their pre-requote mid. This is the first live test of whether the gates buy anything.
4. For each built rung, compare actual misses with expected misses at the mid. Attribute every miss to the class of the missed leg (CLA-106 method).
5. Never count a cashed-out ticket as a win (CLA-098 ledger trap).

---

## 10. Promotion criteria and multiple-testing ledger

| Item | Status | Bar before it goes to Blaine |
|---|---|---|
| R1 Dabble rank by p | Already policy | None |
| R1 Kalshi rank by w | Spec (CLA-381 and here) | Paper replay on ≥ 20 forward slates of compliant pools: a higher value per $1 at the mid than the current builder, with actual − expected misses not worse (date-clustered t > −1) |
| V10 TOO_GOOD | Spec | Log fires on 30 forward slates. Adopt if re-quoted legs are calibrated to their re-quote mid and un-requoted fires would have hit under their ask (any t) |
| V11 QUOTE_STALE | Spec | Paper: legs whose quote is older than 600 s at placement hit under their selection mid at t ≤ −2 on ≥ 300 forward legs, or adopt on Blaine's judgement as hygiene |
| ATS-trend credit or veto | Rejected | Do not re-test without a new mechanism |
| CLV close-beat promotion bar | Rejected | — |
| `TAIL_NO_BOOST` credit | Shadow lead (CLA-381: +7.8 pp, z 2.1) | Forward t ≥ 3.0 on single contracts, both halves positive, about 270 legs at the measured effect (§4.5) |
| NFL wind flags | CLA-086 | Forecast feed stamped 3+ h before kickoff first |

Holdout: Dec 27 and later stays sealed, including the two contaminated pages in §2.2.

Multiple-testing ledger (`CLA-392_scripts/multiple_testing_ledger.jsonl`): 8 families, 53 cells, **0 promotions**.

- At the 5% level, about 2.7 nominal hits are expected by chance, and 3 were seen: the pooled ATS hot-minus-cold contrast (z −2.0), the low-waste fold A cell (−1.5 pp, z −2.1, reversed in fold B), and the high-waste fold A cell (−6.8 pp, z −2.1).
- None of the three reaches the bar, and none drives a rule. The high-waste veto rests on CLA-374 and CLA-381 as well.

---

## 11. Limitations

- **The ladder replay is not a compliant-ticket replay.** Its pools are tracked player props, NO ceilings included, with no player ids on Dec 8–25, so only the game cap applied. It tests the ranking key, not a real ticket.
- **The value comparison is scored at the mid.** It is valid only to the extent the mid is calibrated (§4.1 P3, CLA-381 §3.6). Realised clean-ticket counts (4, 1 and 0) are far too few to test.
- Nested 5x/10x/20x tickets share legs, so their rows are not independent.
- **V10 is measured only on NCAAB.** The live sports never produced a 5 pp gap in the tracked panel, so V10's live effect is untested by construction.
- V11's 600 s comes from one external log plus CLA-114, not from a fitted threshold.
- **The ATS test covers NFL only**, uses binomial errors and the nflverse closing spread, and ignores pushes.
- **Page claims are self-reported** and unverified; buildwithallen and manometer publish no raw bets. They were used only as rules to test against our own data.
- **The 12 new pages were read by a helper.** The two holdout-contaminated regions were not read; anything else in those two files was not used either.
- Protected Picks payout terms are not on disk, so all ticket values are all-hit figures.

---

## 12. Files

All under `research/claude_architect/reports/CLA-392_scripts/`.

| File | Contents |
|---|---|
| `README.md` | Programs P1–P6 verbatim, inputs and golden values |
| `nfl_ats_asof.jsonl` | 15,008 NFL team-games with as-of ATS record, streak and residual |
| `ladder_replay.jsonl` | 100x–1000x attempts by rule and date (none reached) |
| `ladder_replay_small.jsonl` | 5x/10x/20x tickets by rule and date |
| `multiple_testing_ledger.jsonl` | 8 families, 53 cells, 0 promotions |
| `cla392_leg_rules.py` | Reference port of §5 and §8 (standard library only; not executed) |

No production file was edited, and no line numbers of production files are cited.
