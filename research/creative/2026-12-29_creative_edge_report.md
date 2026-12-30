# Side-first, then alt-line: creative edge study (Dec 29, 2026)

Research only. No bets placed, no live placement code or rules changed. All tuning data is pre-holdout (before Dec 28, 2026). Sports are kept separate, and only NBA, NFL, NHL, men's NCAAB, NCAAF and MLB are in scope. Every comparison is logged in `research/creative/multiple_testing_ledger_gb202.csv` (477 hypotheses, 291 with a p-value, BH and Bonferroni adjusted).

## Bottom line

Blaine's method is: pick the side on the main ~50/50 line first, then take the 85–95% alt in that same direction (lean over → YES on a lower number; lean under → NO on a higher number). **On pre-holdout data this method does not beat price-only selection for NBA or NFL props, or for NCAAB spreads and totals.** The reason is that our lean does not pick the main-line side better than the market does. The one place it looks real is **NHL points props**, where alts aligned with the model lean hit 0.969 vs 0.914 price and opposed alts hit 0.806 vs 0.888 (gap difference +0.136 [+0.053, +0.219], p=0.001, BH q=0.12). That rests on 63 legs across 5 games, so it is a candidate to confirm on the holdout, not an edge.

What does hold up as a robust pattern, though it is not significant after correction: **NO on a high number survives minutes collapse, and YES on a low number dies to it.** In NBA props at 0.85–0.95, when the player played under 15 minutes or did not play, NO-high hit 1.000 (n=128) and YES-low hit 0.167 (n=66). 31% of YES-low misses came from DNP or low minutes, and 0% of NO-high misses did. When the player played 15+ minutes the two shapes were similar (YES-low 0.886, NO-high 0.870).

## 1. Side-first alignment (the core test)

Ladder universe: latest pregame Kalshi snapshot per ticker, graded from box scores. Band is ask 0.85–0.95. "Aligned" means the leg's direction matches the lean. The gap is hit rate minus ask, and the difference is aligned gap minus opposed gap, with cluster-robust CIs by game.

| Sport / market | Lean source | Aligned hit vs price (n) | Opposed hit vs price (n) | Gap diff [95% CI] | p | BH q |
|---|---|---|---|---|---|---|
| NBA props | model mean | 0.855 vs 0.895 (863) | 0.874 vs 0.899 (920) | −0.015 [−0.086, +0.056] | 0.68 | 0.98 |
| NBA props | last-10 baseline | 0.858 vs 0.895 (1476) | 0.871 vs 0.897 (1455) | −0.011 [−0.057, +0.034] | 0.63 | 0.95 |
| NBA props | book consensus line | 0.902 vs 0.896 (377) | 0.878 vs 0.905 (319) | +0.034 [−0.015, +0.082] | 0.18 | 0.78 |
| NBA props | model vs book | 0.847 vs 0.896 (613) | 0.901 vs 0.897 (705) | −0.053 [−0.093, −0.013] | 0.010 | 0.31 |
| NFL props | model mean | 0.896 vs 0.896 (182) | 0.899 vs 0.895 (316) | −0.004 [−0.060, +0.052] | 0.88 | 1.00 |
| NHL props (points) | model mean | 0.969 vs 0.914 (32) | 0.806 vs 0.888 (31) | +0.136 [+0.053, +0.219] | 0.001 | 0.12 |
| NHL props | last-10 baseline | 0.913 vs 0.904 (346) | 0.912 vs 0.899 (114) | −0.004 [−0.072, +0.063] | 0.90 | — |
| NBA game lines (sim) | model | 0.956 vs 0.902 (225) | 0.873 vs 0.901 (126) | +0.081 [−0.043, +0.206] | 0.20 | 0.78 |
| NHL game lines (sim) | model | 0.886 vs 0.892 (35) | 0.944 vs 0.883 (18) | −0.068 [−0.206, +0.070] | 0.33 | — |
| NCAAB spreads | model | 0.884 vs 0.898 (2349) | 0.869 vs 0.897 (1455) | +0.014 [−0.009, +0.038] | 0.24 | — |
| NCAAB totals | model | 0.883 vs 0.901 (3870) | 0.882 vs 0.900 (3828) | +0.000 [−0.020, +0.020] | 0.98 | — |
| NCAAB moneylines | model | 0.888 vs 0.896 (241) | 0.883 vs 0.897 (230) | +0.006 [−0.074, +0.086] | 0.89 | — |
| Placed NBA props (distinct legs) | model mean | 0.879 vs 0.896 (348) | 0.905 vs 0.905 (221) | −0.016 [−0.073, +0.040] | 0.57 | — |

Lean strength: splitting into weak and strong leans does not rescue alignment. NBA model props, strong lean: −0.005 (p=0.87). Book lean, strong: +0.044 (p=0.20).

Distance down the alt ladder: no consistent pattern. One cell favors aligned alts: NBA baseline strong lean, ≤1 rung from main, aligned gap −0.018 vs opposed −0.122. The neighboring cell reverses it: NBA baseline weak lean, ≤1 rung, aligned −0.075 vs opposed −0.016. So there is no reliable rule for how far down the ladder to go.

Past misses against the lean: of 63 missed placed NBA prop legs in the band that had a model lean and a main line, 21 (33%) were alts against the model's main-line lean. Opposed legs were 221 of 569 (39%) of that set, so misses were not concentrated in opposed alts.

### Why alignment fails: lean quality
Accuracy at picking the main-line side, compared with simply taking the market favorite:

| Sport / market | Lean | Accuracy | Market favorite |
|---|---|---|---|
| NBA points | model | 0.586 | 0.590 |
| NBA rebounds | model | 0.553 | 0.555 |
| NBA props | book line | 0.578–0.585 | 0.585 |
| NBA props | model vs book | 0.498–0.512 | 0.56–0.60 |
| NFL receiving yards | model | 0.393 | 0.585 |
| NFL rushing yards | model | 0.681 | 0.553 |
| NHL points | model | 0.664 | 0.673 |
| NHL points | baseline | 0.592 | 0.642 |

No lean beats the market's own main-line side. A "model disagrees with the book" lean is worse than the market, which fits the earlier finding that large model edges are overconfidence. Side-first can only help if the lean is sharper than the market, and right now only a sharper lean (sharp-book consensus, better minutes projections) could change that.

## 2. YES-low vs NO-high at the same price (0.85–0.95)

| Sport / market | YES-low hit vs price (n) | NO-high hit vs price (n) | Gap diff NO−YES [CI] | p | Verdict |
|---|---|---|---|---|---|
| NBA points | 0.785 vs 0.889 (237) | 0.887 vs 0.901 (487) | +0.091 [+0.009, +0.173] | 0.029 | prefer NO-high (not after BH, q=0.43) |
| NBA rebounds | 0.854 vs 0.900 (397) | 0.862 vs 0.897 (441) | +0.011 | 0.71 | no difference |
| NBA assists | 0.865 vs 0.897 (193) | 0.894 vs 0.894 (368) | +0.031 | 0.41 | no difference |
| NBA threes | 0.874 vs 0.898 (214) | 0.878 vs 0.900 (492) | +0.003 | 0.94 | no difference |
| NBA PRA | 0.837 vs 0.873 (92) | 0.867 vs 0.880 (128) | +0.024 | 0.67 | no difference |
| NBA props pooled | 0.844 vs 0.895 (1133) | 0.879 vs 0.897 (1916) | +0.033 [−0.014, +0.080] | 0.17 | slight NO-high |
| NBA totals | 0.861 vs 0.901 (173) | 0.933 vs 0.899 (194) | +0.073 [−0.048, +0.194] | 0.24 | slight NO-high |
| NBA spreads | none in band | 0.854 vs 0.903 (308) | — | — | NO-high only |
| NFL props pooled | 0.824 vs 0.877 (159) | 0.910 vs 0.899 (871) | +0.064 [+0.002, +0.125] | 0.042 | prefer NO-high (q=0.43) |
| NFL passing yards | 0.800 vs 0.885 (25) | 1.000 vs 0.902 (52) | +0.183 | 0.037 | prefer NO-high, small n |
| NFL totals | 0.750 vs 0.895 (32) | 1.000 vs 0.897 (38) | +0.248 | 0.033 | prefer NO-high, small n |
| NHL points / goals | none in band | 0.914 vs 0.904 (232) | — | — | NO-high only |
| NHL totals | 0.944 vs 0.882 (18) | 0.889 vs 0.906 (18) | −0.079 | 0.39 | no difference |
| NCAAB totals | 0.878 vs 0.902 (3701) | 0.888 vs 0.900 (3989) | +0.011 [−0.009, +0.032] | 0.27 | no difference |
| Placed NFL receptions | YES 0.857 vs 0.903 (35) | NO 0.955 vs 0.909 (22) | +0.092 | 0.031 | prefer NO |
| Placed NFL receiving yards | YES 0.803 vs 0.884 (61) | NO 0.949 vs 0.900 (78) | +0.129 | 0.053 | prefer NO |
| Placed NBA team totals | YES 0.909 vs 0.904 (88) | NO 0.968 vs 0.891 (31) | +0.072 | 0.13 | slight NO |

Multiple testing: of 291 tested comparisons, only one reaches BH q<0.10. That is NFL passing yards at the 0.80–0.85 band, where NO-high beats YES-low by +0.358 (q=0.089). It sits below the 85% floor, so it cannot be used on ladders. Nothing at 0.85–0.95 survives correction.

Minutes and role (NBA props, ladder): collapse rate (under 15 minutes or DNP) is 0.234 for low-role players (last-5 average under 20 minutes), 0.071 for rotation players and 0.047 for secure starters (28+ minutes).

PROT: placed NBA PROT YES legs at 0.85–0.95 hit 0.863 vs 0.899 price (n=585). Non-PROT YES hit 0.902 vs 0.898. Placed NFL PROT YES hit 0.755 vs 0.896 (n=98). PROT stays on per the standing rule. This is flagged only as a watch item.

Ladder-up (same player, market and side; highest vs lowest rung above the floor): paired gap differences are within noise. NBA NO +0.020 (p=0.22), NFL NO −0.009 (p=0.34), NBA YES −0.032 (p=0.72). Higher NO rungs hit more often but cost more, so there is no edge from laddering up.

Fragility ranking (NBA props, top-K per slate, one leg per player, 4 slates): low-fragility selection mostly picks NO-high. At K=10 it hit 0.925 vs 0.940 price, and price-only hit 0.975. It is not better than price.

## 3. Live, period, NCAAF, MLB
- Live placed legs at 0.85–0.95: NO 0.890 vs 0.903 (n=209), YES 0.871 vs 0.901 (n=233). Pregame: NO 0.913, YES 0.891. Live legs ran slightly below price on both sides. There is no live ladder history to test alignment live.
- Period/1H placed legs: 46 in band (NO 0.824 n=17, YES 0.966 n=29). Too few to judge.
- NCAAF: only 68 placed legs and no prop ladders. NCAAF spread/total snapshots exist for Dec 30 only. No historical test was possible.
- MLB: the lake has only Retrosheet gamelogs and schedule, with no Kalshi ladder history. Not testable.

## 4. Proposed selection rule (shadow only, default OFF)
Implemented in `research/creative/side_first_selector.py`. It is enabled only with `SIDE_FIRST_ALT=1` or `--enable`, and nothing in the live path imports it.
1. Find the main rung (YES mid closest to 0.50) for each player/market, team spread, team total or game total.
2. Lean = model projection − main line. Props use the forecast mean, falling back to the predictions pmf mean and then the last-10 average. Game lines use the simulation median. NCAAB uses the capture forecast mean.
3. Keep legs with ask 0.85–0.95 that are aligned with the lean and are YES-low or NO-high. Drop opposed alts.
4. Score = ask − 0.03 × fragility × [YES-low and NBA prop]. Fragility = 0.5·role risk + 0.2·minutes volatility + 0.2·bench risk. Keep one leg per group.
5. The standing gates still apply: 85% floor on ask and model_p, PROT on, and the model check on every leg.

Because the backtest does not support it, the recommendation is to **keep this OFF** and shadow-log it, especially for NHL points, through the Dec 28+ holdout before any live use. A softer, evidence-leaning tiebreak that does not depend on the lean: at equal price, prefer NO-high over YES-low on low-role or volatile-minutes players. This is for Blaine to approve or reject. It is not an edge after correction.

## 5. Dec 30 dry run (no orders)
Public Kalshi open markets were fetched at about 9:57 PM PT Dec 29. NBA props were listed for only 2 games (NYK@UTA, NOP@DET). There were no NFL games on Dec 30 and no NHL prop markets listed.
- 2,459 markets, 302 ladder groups, 243 with a lean, 692 side-rows in the 0.85–0.95 band.
- The side-first rule would pick 168 legs (one per group). Price-only picks 233.
- Current prewarm pool: 201 legs on Dec 30 games, 183 matched to a ladder, 175 with a lean. **68 of 175 (39%) are alts against the model's main-line lean.** By sport: NCAAB 52 of 123, NBA 10 of 39, NHL 5 of 10, NCAAF 1 of 3.
- Examples of opposed pool legs: NCAAB totals NO on high numbers while the model leans over (for example MORE@UTM NO 163.5, model total about 6.7 above the 141.5 main line). NBA Brunson 20+ points YES at 0.87 while the model mean is 1.5 below the main line. Josh Hart 4+ rebounds YES at 0.91 while the model leans under.
- Most opposed legs are NO-high on spreads, totals or team totals priced 0.95–0.99. Historically those opposed NO-high legs hit about as often as aligned ones, so dropping them is not supported by the backtest.
- Outputs: `research/creative/work/dryrun_2026-12-30.json`, `research/creative/work/dryrun_pool_classified.csv`.

## 6. Paid data that could sharpen the lean (not purchased)
Side-first only works if the lean beats the market, so paid data is worth it only if it improves the lean.
| Tool | Price (vendor page, Dec 29) | What it unlocks |
|---|---|---|
| The Odds API (already have a key) | Free 500 credits/mo; 20K $30/mo; 100K $59/mo; 5M $119/mo; 15M $249/mo. https://the-odds-api.com/ | Book consensus main and alt lines. The book lean was the best lean source for NBA props (+0.034, p=0.18). More historical alt ladders would let us test it properly. |
| SportsGameOdds | Free tier; Rookie $99/mo; Pro $299/mo. https://sportsgameodds.com/pricing | A second book source with player props and history, to cross-check consensus. Pro is over budget. |
Recommendation: spend nothing new yet. First use the existing Odds API quota to build book-consensus leans for NHL points, the only market where alignment showed a signal, and confirm on the holdout.

## Limits
- Ladder history covers only NBA Dec 23–27, NFL Dec 24–27 and NHL Dec 26–27, so samples are small and game clusters are few.
- Model forecast coverage is partial.
- Book alt ladders had no-vig prices that topped out near 0.90, so the 0.85–0.95 book-alt test was empty.
