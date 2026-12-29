# Methods literature review — 2026-11-10 (whole pipeline)

Paper-only. No bets, no live-DB writes, `promotion=false`. Steal methods, not picks. Hidden instructions on scraped pages, if any, were ignored.

This extends [PAPERS_REVIEW.md](PAPERS_REVIEW.md) (2026-10-20) and [jane_street_deep_dive_2026-11-10.md](jane_street_deep_dive_2026-11-10.md). It is not limited to overconfidence / selected-leg haircuts. Techniques are mapped across props, game lines, parlays / Kalshi combos, labels / point-in-time data, early-season shrinkage, CFB/NFL, calibration, and paper sizing.

Primary sources were fetched this run (Firecrawl searches + 8 page scrapes; arXiv and open PDFs saved under `.firecrawl/methods/`). Local copies and a URL list: `research/methods_literature_2026-11-10/SOURCES.md`.

**Codex:** a supervisor was already running nine workstreams (props_32, gamelines_69, calibaudit_49, megaparlay_56, etc.). I did not start a competing Codex job or buy credits. Last logged weekly use in COACH_LOG was ~26–27% at 22:23 PT Nov 9; I did not independently re-verify a Usage-UI percentage or claim a reset. Paper tests below were run locally on stored Nov 5 / Nov 9 panels.

---

## What was already in the repo (not re-derived)

PAPERS_REVIEW already covers padding / hierarchical shrinkage, opportunity × rate, NGBoost-NB, Shin / power no-vig, CLV, Walsh & Joshi (plus the 2025 corrigendum), Gneiting–Raftery proper scores, Baker–McHale and fractional Kelly, Whelan parlays, Dabble break-evens, Moshrefi Kalshi timing, and walk-forward / SPA / PBO backtests.

The Jane Street dive already covers adverse selection as selected-leg winner's curse, Flex-style event graphs, vendor-revision lookahead, purged CV, recency weights with a p* check, and the gap-scaled haircut C (`c=0.10` fit on Nov 5, better calibrated on Nov 9, still not promoted).

This note adds sources and mappings that were thin or missing there.

---

## Per-area takeaways (primary sources, concrete techniques)

### 1. NBA / NHL player props — minutes, usage, unders vs overs

**Minutes are the opportunity model, and should be a distribution plus a news-conditional shift, not a single number.** [Rotogrinders, “Accurately Predicting Minutes in NBA DFS”](https://rotogrinders.com/fantasy/lessons/accurately-predicting-minutes-nba-dfs) uses a simple baseline `(0.75 × season MPG) + (0.25 × last-five MPG)`, then adjusts for injuries (redistribute the starter’s minutes) and for blowout risk (avoid or haircut the expected loser in a large spread). Game logs are treated as misleading without the reason for the minutes. [Unabated’s NBA prop guide](https://unabated.com/post/fine-tune-your-nba-prop-betting-strategy-using-unabated-nba) makes the same claim more sharply: the heart of an NBA projection is minutes; one late scratch redistributes the whole slate; they ship *conditional* projection sets (player in vs out) rather than one line. That is the practical version of Jane Street’s Flex event graph.

**Rates should be shrunk separately from minutes, with attribute-informed priors and recency weights.** [Jeremias Engelmann, “How to accurately predict NBA player stats”](https://jeremiasengelmann.substack.com/p/how-to-accurately-predict-nba-player) (three methods for true-skill rates): (i) penalized regression with CV-chosen shrink to the league mean; (ii) recency / importance weights (early attempts inform more than later ones once a sample exists; also sample-weight recent games); (iii) attribute-specific priors (e.g. block rate prior by height, not a common zero). He cites ~750 3PA before signal outweighs noise for 3P% — consistent with Medvedovsky padding already in PAPERS_REVIEW. Transfer: do not use one pad X for every stat and every player type; put the prior on the *rate*, and keep minutes as its own uncertain input.

**Mapping to us.** coach_65 / props_29 already flagged CLE–CHA Nov 9 misses as minutes errors, and props_30’s minutes-uncertainty challenger was mixed/null. The literature says the missing piece is probably not “add a minutes feature” but *propagate a minutes distribution* (including out / restriction / blowout / redistribution scenarios) through the count model so P(over) = E[F(line | minutes)], not F(line | E[minutes]). That fattens tails and should move unders and close lines more than heavy favorites. Also test unders and overs separately (see tests below).

### 2. Game lines / totals / team totals — one joint, not a menu of disconnected probs

**Dixon–Coles is still the industry reference, but the 1997 low-score patch is too narrow.** [Michels, Ötting & Karlis (2023), “Extending the Dixon and Coles model”](https://arxiv.org/abs/2307.02139) keep the DC idea of shifting mass relative to independence, but allow shifts on scores other than 0-0 / 0-1 / 1-0 / 1-1 and allow non-Poisson marginals. [Petretta, Schiavon & Diquigiovanni (2022), “Mar-Co”](https://arxiv.org/abs/2103.07272) change the dependence structure while keeping DC’s simplicity, and argue the usual independence + Poisson assumptions are not innocuous, especially for under/over markets.

**Price the whole score matrix from one model (or invert the market’s matrix into one model).** [Feng, Polson & Xu (2017)](https://arxiv.org/abs/1604.03614) fit a Skellam process to the *full* market odds matrix on EPL scores, then read implied scoring rates and an “implied volatility.” Moneyline, spread, and total then come from the same fitted rates, so they cannot disagree. That is the right fix for “mutually inconsistent menu probs,” better than patching individual contracts after the fact.

**NHL: model regulation and overtime separately; don’t just inflate one-goal scores.** [Everett, “Hockey Modeling”](https://everettsprojects.com/hockey-modeling-less-code-more-math-1/) (parts 1, 3, 4): regulation ~ Poisson/Skellam; OT is a sudden-death exponential race, P(home wins OT) = λ_H / (λ_H + λ_A), with shootouts as a further layer. [Buttrey (JSM 2015)](https://ww2.amstat.org/meetings/proceedings/2015/data/assets/pdf/233899.pdf) adds a penalty/manpower Markov layer plus simulation. gamelines_68’s one-goal-finish challenger was rejected; the literature’s alternative is this *structural* OT/SO split, not a one-goal fudge factor. (Buttrey also reported a profitable betting simulation on 2010–15 data — treat that as stale and unreplicated, not a pick source.)

**Mixing model rates with market-implied rates belongs *inside* the score model.** [Egidi, Pauli & Torelli (2018)](https://arxiv.org/abs/1802.08848) use a hierarchical Bayesian Poisson whose team scoring rates are a convex combination of historical parameters and bookmaker-implied rates, plus an autoregressive season effect. That is earlier and cleaner than a post-hoc p haircut.

### 3. Same-game / cross-game parlays and Kalshi combos

**All parlay and combo prices should be marginals of one coherent joint.** [Rana (2026), “ParlayMarket”](https://arxiv.org/abs/2603.22596) is directly about this: a pairwise exponential-family belief state so every base contract and every parlay is a marginal of one distribution (O(M²) statistics, not 2^M). Independence quotes are shown to be *structurally* wrong when outcomes are correlated, and trading does not fix them if the mechanism has no correlation state. On Kalshi, they report combo markets with much wider spreads than base markets (Table 1: average spread 11.89 on 549 combo markets vs tighter base markets, open interest 1,000–2,000). Replay on historical Kalshi combo data is used as a quoting engine, not as “here are picks.”

Older but related: [Chen & Pennock / Xia (2012)](https://arxiv.org/abs/1202.3756) — combinatorial prediction-market prices as a Bayesian network; structure-preserving securities.

**Practitioner pricing: the “correlation tax” is the book’s joint vs independence.** [Wizard of Odds, SGP correlation](https://wizardofodds.com/article/same-game-parlays-the-mathematics-of-correlation/) and [OddsIndex’s SGP guide](https://oddsindex.com/guides/same-game-parlay-correlation) (example: independence parlay +596 vs booked +350 on a QB yards / TE yards / game over). Sportsbooks that used to ban correlated parlays now sell them at a hold they control. Transfer: for Dabble 16 and Kalshi combos, *never* multiply selected-leg probabilities; estimate same-team / same-game residual correlation from our own panels (test below) and use a pairwise or Gaussian / vine copula, or a score-level simulation, matching ParlayMarket’s “one joint” idea. Cross-game legs can stay closer to independence.

### 4. Label quality and point-in-time data

Already the Jane Street “Wrestling the World into Rows” lesson, plus dabble_38 (NHL player-level box restatements with unchanged team totals) and dabble_40 (missing NBA stat keys). Additional practice: treat live vendor box updates as a stream ([Sportradar live game retrieval](https://developer.sportradar.com/basketball/docs/nba-ig-live-game-retrieval)), and grade / train only on the *first* settled values we actually had, with a later-revision audit. First-seen vs lock lines already sit in PAPERS_REVIEW’s leakage list; keep them as a first-class snapshot, not a footnote. No new paper tonight overturned that.

### 5. Early-season shrinkage, recency, regime change

**Exponential time-decay in the likelihood** is the Dixon–Coles default (φ down-weights old matches); Michels et al. keep it; Egidi et al. use autoregressive team effects. That is the right default for role changes and “this season is not last season,” with the Jane Street p* check so a small model doesn’t ignore the weights.

**Bayesian online changepoint detection (BOCD)** — [Adams & MacKay (2007)](https://arxiv.org/abs/0710.3742), explained by [Gundersen](https://gregorygundersen.com/blog/2019/08/13/bocd/); extension in [Agudelo-España et al. (2020)](https://proceedings.mlr.press/v124/agudelo-espana20a/agudelo-espana20a.pdf) that also predicts time-to-next-change. Transfer: run a cheap BOCD (or a two-regime EWMA) on a player’s minutes, usage, or a team’s scoring rate, and widen uncertainty / shrink toward the prior when the run-length posterior is young. This is how you formalize “he looks different since the trade / injury / coaching change” without a hard breakpoint we picked by hand.

**Attribute-informed and preseason priors** (Engelmann; Power Rank CFB, next section) beat “regressed to the league mean after three games.”

### 6. Calibration and decision-aware scoring (not just one haircut)

**The question is not “is the model accurate?” but “does it carry information the margin-free close has not already absorbed?”** [“Does a Structural Model Add Anything to the Closing Price?” (2026, arXiv:2608.11505)](https://arxiv.org/abs/2608.11505) formalizes this as the fitted weight in a *logarithmic opinion pool* on 19 Serie A seasons (7,220 matches). A tuned Dixon–Coles model was slightly *better calibrated* than the market on the home-win margin (slope 0.995 vs 1.103) but worse on RPS / sharpness; the fitted pool weight on the structural model was **0.000** in every test season. Shots-on-target added information relative to a goals-only model (weight 0.35) and still **0.000 vs the market**. Constructive lesson: hunt residual / news / menu-consistency edges, not a better 1X2 forecast; and *fit the pool weight on a real validation window*, expecting a boundary at 0 when you have nothing.

**Venn-Abers / set-valued calibration gives a band, not a point, with finite-sample guarantees.** Isotonic and histogram binning are only asymptotically calibrated. [van der Laan & Alaa (2025)](https://arxiv.org/abs/2502.05676) generalize Vovk’s Venn-Abers to broader losses and produce prediction bands that capture epistemic uncertainty; [Toccaceli’s tutorial](https://cml.rhul.ac.uk/people/ptocca/HomePage/Toccaceli_CP___Venn_Tutorial.pdf) is the readable intro (Vovk, Gammerman, Shafer). Transfer: report a Venn-Abers interval around selected-leg p, and shrink or no-bet when the band crosses the ask. This is the same spirit as the Estimathon rule (punish misses harder than width) already noted in the Jane Street dive.

Proper scores (log loss / Brier / CRPS) remain the selection metrics (Gneiting & Raftery; already in PAPERS_REVIEW). Utility / paper PnL is a *decision* score and can disagree with log loss on a small slate — we already saw that on Nov 5 vs Nov 9.

### 7. CFB and NFL (under-built)

**Do not throw away preseason information once week 1 arrives.** [The Power Rank, “essential guide to predictive college football rankings”](https://thepowerrank.com/guide-cfb-rankings/): over 10 years / 339 bowl games, preseason Coaches poll 59.9% SU and preseason AP 58.8%, vs closing-line favorites 61.5%. Later human polls were *worse* at bowls than the preseason ballot. The plausible mechanism is a wisdom-of-crowds prior (recruiting, returning production, coaching) that in-season noise overwrites too quickly. Computer systems to treat as features, not oracles: Sagarin, ESPN FPI (expected-points based), SP+, Massey-Peabody; Massey’s aggregator is the catalog. Transfer: CFB/NFL team ratings should be a market + preseason-prior + slowly updated in-season state (Glicko RD / BOCD), with larger RD in week 1–4 and after FCS/cupcake games. NFL props remain the opportunity × rate plan in PAPERS_REVIEW (routes × TPRR, etc.); this note does not replace that.

### 8. Risk / sizing (paper only; real-money auto-bet still paused)

**Account for uncertainty in p; do not use a fixed half-Kelly as the theory.** PAPERS_REVIEW already has [Baker & McHale (2013)](https://pubsonline.informs.org/doi/10.1287/deca.2013.0271): shrink Kelly by `k* = e² / (e² + (b+1)²σ²)` where `e = (b+1)p̂ − 1` and σ is the *standard error of p̂*. [Chu, Wu & Swartz, “Modified Kelly Criteria”](https://www.sfu.ca/~tswartz/papers/kelly.pdf) put this in a decision-theoretic frame: p is unknown; minimax is too conservative to be usable; Bayes with a Beta prior and a growth-style loss yields fractions *below* full Kelly; in their worked example the preferred estimator is close to half-Kelly, which is a rationale for half-Kelly, not a law. Different loss functions change the fraction a lot. [Insley, Mok & Swartz (2004)](https://www.sfu.ca/~tswartz/papers/kelly.pdf) (cited therein): simultaneous same-day wagers need a joint log-utility solve (same point as Whitrow in PAPERS_REVIEW). [MacLean, Thorp & Ziemba](https://www.stat.berkeley.edu/%7Ealdous/157/Papers/Good_Bad_Kelly.pdf) still apply: full Kelly has brutal drawdowns if p is off.

Walsh & Joshi’s 2025 corrigendum already warned that eighth-Kelly lost money even with the better-calibrated model. Transfer: implement Baker–McHale (or Chu–Swartz Beta) with σ from a walk-forward SE or from interval width, cap at ¼ or ½ Kelly, and optimize a slate jointly. Do not treat residual Brier RMSE as σ — that includes irreducible Bernoulli noise and over-shrinks (see tests).

---

## Ranked ideas (expected value × testability, whole pipeline)

1. **Minutes / opportunity as a scenario distribution, propagated through the count model** (Rotogrinders baseline + Unabated conditionals + Engelmann rates). Highest EV for NBA props; testability high once projected minutes and injury states are joined at decision time. Matches the open coach_65 / props_29 finding.
2. **One coherent joint for each game menu** (Skellam / extended Dixon–Coles / Everett OT split for NHL; ParlayMarket pairwise state for parlays and Kalshi combos). Highest EV for inconsistent NHL menus and same-game parlays. Testability medium-high; megaparlay is already on consistency witnesses — hook the *generative* joint, not only a repair.
3. **Logarithmic opinion pool vs no-vig close, with the weight frozen on a real validation window** (arXiv:2608.11505). Diagnostic first: if fitted w_model ≈ 0, stop betting the structural p against the close and hunt residuals. Tested tonight (and it warned us).
4. **Same-team residual correlation (or a pairwise copula) for parlays / Dabble / Kalshi combos**, never independence. Tested tonight on stored panels. High testability, high EV for combo products.
5. **Venn-Abers or at least interval forecasts around p and around the stat** (van der Laan 2025; Estimathon). Use the band vs the ask as a no-bet gate. Medium testability; we checked Gaussian interval coverage on Nov 5 only.
6. **Split calibration and shrinkage by over vs under, and by opportunity band**, rather than one selected-leg haircut. Tested tonight; unders and low-minute bands looked worse on Nov 9 (small, dependent sample).
7. **CFB/NFL: keep a strong preseason / market prior, update slowly, carry a rating deviation** (Power Rank; Glicko; Dixon–Coles decay; BOCD). High EV because those sports are under-built; testability waits on a real CFB forecast panel.
8. **Uncertainty-adjusted Kelly (Baker–McHale / Chu–Swartz) with the right σ, joint slate cap, paper only.** Medium EV until real-money resumes; easy to implement wrong (see test 6).

Not ranked as promotions: copying Buttrey or KTH thesis “value bets,” or any outside capper’s picks.

---

## Paper tests tonight

Same sealed NBA prop panels as the Jane Street dive: **Nov 5 fit** (51 resolved selected legs, 2 games, decision-time Kalshi quotes from `props_round_4`) and **Nov 9 holdout** (102 resolved of 112 selected, 8 games, 10 unresolved, quotes from `props_round_21`). Rows in a game are dependent. `promotion=false`. Script: `research/methods_literature_2026-11-10/paper_tests.py`. Output: `paper_tests.json`.

### Test 1 — logarithmic opinion pool (from arXiv:2608.11505)

Fit the pool weight `w` on Nov 5 log loss (`p ∝ p_model^w p_mkt^{1-w}`, renormalized). The fit chose **w = 0.9** (almost all model). A linear blend fit chose **a_mkt = 0** (all model). That is the opposite of the Serie A paper’s w = 0, because Nov 5 was already well calibrated (47/51, mean p 92.0% vs 92.2% hits) and is only two games.

On Nov 9 holdout the fitted pool **failed** the transfer: 86/102 (84.3%) vs mean p 90.8% (still +6.5 pt), log loss 0.444 vs model 0.454 and market 0.394. Frozen **form C (c = 0.10, not refit)** remained best among these rules (mean p 84.5%, +0.15 pt, Brier 0.119, log loss 0.389), slightly ahead of raw market and ahead of a 50/50 linear blend (mean p 87.2%, +2.9 pt, log loss 0.407).

**Lesson:** a blend weight fit on one short, already-calibrated slate is not a market-information test. The 7,220-match paper is the right *method*; tonight’s fit is a cautionary sample. Do not promote the fitted w. Form C and the 50/50 (already frozen by coach_67 for a Nov 10 prospective check) still need that later date. Form C looked better than 50/50 on this already-inspected Nov 9 set, so that comparison is not independent evidence.

### Test 2 — same-game residual correlation (parlays / combos)

YES/over sides only, residual `y − p_model`, pairwise within a game.

On the **full Nov 9 offered menu** (156,226 pairs, 8 games): overall residual Pearson is only **0.016**, but it is not symmetric. **Same-team** pairs: **0.082**, and the joint hit rate is 1.8 pt above independence (0.196 vs 0.178). **Opposing-team** pairs: **−0.054**, joint almost exactly at independence. Same-market vs different-market was a much smaller split.

Selected-leg pairs are too few and too high-p for a stable residual correlation (pooled selected 94 pairs, Pearson −0.10, joint ≈ independence). Do not read a “selected parlays are uncorrelated” story from that.

**Lesson:** independence is an acceptable approximation for cross-team, cross-game legs and a bad one for same-team legs (QB–receiver, teammate PRA, etc.). This supports a pairwise / copula / simulation joint for Dabble and Kalshi combos. Eight games only; not a published correlation matrix.

### Test 3 — overs vs unders

Kalshi YES = over the listed line, NO = under. Nov 9 **selected-leg overconfidence was concentrated on unders**: NO 55/69 (79.7%, Wilson 68.8–87.5%) vs mean p 91.8% (**+12.1 pt**). YES 31/33 (93.9%, Wilson 80.4–98.3%) vs mean p 90.5% (**−3.4 pt**, slightly underconfident). The market was also high on those unders, but by less (+5.1 pt). On the **full offered menu**, both sides were close to calibrated (YES 43.7% vs 42.0% mean p; NO 55.7% vs 57.4%).

Nov 5 selected was 45 unders / 6 overs and was already calibrated, so this is not a stable “fade selected unders” rule. It is a reason to *report and shrink by side*, and to check whether minutes uncertainty hits unders harder. `promotion=false`.

### Test 4 — interval coverage of `original_predictive_sd` (Nov 5 only)

Nov 9 grades in this file have no mean/sd. On Nov 5, 951 offered rows / 2 games: Gaussian coverage was **47.8% / 86.1% / 97.7%** at nominal 50/80/95% (slightly conservative tails; mean z ≈ 0.04, sd of z ≈ 0.94). Selected (n=51): 43% / 82% / 98%, mean z **+0.41** (selected actuals ran a bit above the projected mean). Intervals were not badly over-tight on this date. Two games only; do not declare the predictive SD calibrated. Useful as a baseline for a later Venn-Abers / conformal check, especially on Nov 9+ once mean/sd are joined.

### Test 5 — actual-minutes band (weak proxy)

Projected minutes were not on these grade files, so this uses *actual* minutes bands (not decision-time). Nov 9 selected: **≤24 min** 23/28 (82.1%) vs mean p 92.6% (+10.5 pt); **>24 min** 63/74 (85.1%) vs 90.9% (+5.8 pt). Direction matches opportunity uncertainty; it is slightly leaked as a diagnostic and the ≤24 n is 28. A real test needs projected-minute scenarios at lock.

### Test 6 — Baker–McHale paper sizing (methodology check, not a result)

If you plug residual RMSE of `(p − y)` in as σ, you get σ ≈ 0.26 on Nov 5 — essentially Bernoulli noise at p ≈ 0.92, not the standard error of p̂. Baker–McHale then shrinks almost all the way to zero (mean fraction 0.9–1.7% vs full Kelly 22–30% on these legs). That is a **failed implementation**, not evidence that the formula is useless. Paper wealth paths under that wrong σ are not informative and are not reported as a finding. The correct σ is an estimator SE (walk-forward, or a Venn-Abers / predictive-SD width mapped to p). Full Kelly without that shrink is still the dangerous default (MacLean/Thorp; Chu–Swartz; Walsh & Joshi corrigendum).

---

## Decision

Nothing here is promoted. The most useful immediate methods, in order, are: (1) minutes-scenario propagation for props, (2) a generative coherent joint for NHL menus and same-team parlays, (3) keep form C / 50/50 as *candidates* and grade them on Nov 10+ without refitting, (4) estimate a same-team correlation (or copula) for combo pricing, (5) split calibration by over/under. Existing supervisor streams can hook these without a new Codex workstream: props (minutes + over/under split), megaparlay (pairwise joint), gamelines (regulation + OT, not a one-goal patch), calibaudit (do not fit a blend weight on a single already-inspected slate).

---

## Files

- `research/methods_literature_2026-11-10.md` (this note)
- `research/methods_literature_2026-11-10/SOURCES.md`
- `research/methods_literature_2026-11-10/paper_tests.py`
- `research/methods_literature_2026-11-10/paper_tests.json`
- Source cache: `.firecrawl/methods/` (search JSON, `pdfs/`, `txt/`, `pages/`)
