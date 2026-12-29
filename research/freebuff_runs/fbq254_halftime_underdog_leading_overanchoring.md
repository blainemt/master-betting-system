# FBQ-254: Halftime Underdog-Leading & Pregame-Spread Over-Anchoring Forensics

## Design
The primary analysis uses the verified FBQ-224 NCAAB panel and chronological folds F1/F2/F3. The underdog-leading subset is defined as `fav_h1_margin < 0`; target is whether that underdog wins the game. The challenger is a train-only regularized logistic model using pregame spread magnitude, halftime underdog margin, a >=6-point regime indicator, halftime total, prior tempo, dog-home, and neutral-site status. The comparator is FBQ-224 linear diffusion. Bootstrap intervals use 1,000 date and game-cluster resamples.

## Results
### F1
- Train/test underdog-leading games: 1,746/1,804; test dates: 144; gid overlap: 0.
- `all` n=1804: challenger Brier 0.20519 vs linear 0.20435; log-loss 0.59512 vs 0.59308.
- `h1_1_to_5` n=926: challenger Brier 0.22081 vs linear 0.22022; log-loss 0.62947 vs 0.62844.
- `h1_ge6` n=878: challenger Brier 0.18871 vs linear 0.18761; log-loss 0.55889 vs 0.55579.
### F2
- Train/test underdog-leading games: 3,550/1,781; test dates: 142; gid overlap: 0.
- `all` n=1781: challenger Brier 0.21006 vs linear 0.20933; log-loss 0.60559 vs 0.60398.
- `h1_1_to_5` n=881: challenger Brier 0.23150 vs linear 0.23046; log-loss 0.65364 vs 0.65128.
- `h1_ge6` n=900: challenger Brier 0.18908 vs linear 0.18865; log-loss 0.55854 vs 0.55767.
### F3
- Train/test underdog-leading games: 5,331/555; test dates: 47; gid overlap: 0.
- `all` n=555: challenger Brier 0.18980 vs linear 0.18985; log-loss 0.55854 vs 0.55851.
- `h1_1_to_5` n=264: challenger Brier 0.21334 vs linear 0.21550; log-loss 0.60988 vs 0.61549.
- `h1_ge6` n=291: challenger Brier 0.16845 vs linear 0.16657; log-loss 0.51197 vs 0.50681.

## Anchoring Coefficients
Positive dog-spread coefficient means the pregame underdog prior increases dog win probability; positive dog halftime-margin coefficient means current halftime information increases it. The >=6 indicator is a regime shift, not a causal Bayesian weight. Raw-scale log-odds coefficients (spread, halftime margin, >=6 indicator) were: F1 (-0.1037, 0.1479, -0.0392); F2 (-0.1259, 0.1462, 0.0499); F3 (-0.1250, 0.1467, -0.0068). The spread coefficient is negative in all folds while the halftime-margin coefficient is positive, with no corrected regime-shift evidence.

## Forward Secondary Check
The existing FBQ-224 near-halftime underdog-leading forward panel is reported without refit: n=11, hit=0.8181818181818182, taker ROI=0.2022036322466905, date CI=[0.14468864468864465, 0.282051282051282], game CI=[-0.1858639475566953, 0.5572345701294047]. Its stored fee calculation used `ceil(0.07*p*(1-p)*100)/100`; maker stress used `ceil(0.0175*p*(1-p)*100)/100`.

## Market / NBA Coverage
`odds_hist.db` was not queried because its verified schema contains only player prop lines and no halftime game-market snapshots. No NBA game-level halftime panel or 1H shooting-luck field was available. Therefore no honest NBA replication or historical fee-adjusted market ROI can be estimated here.

## Multiplicity and Verdict
The primary comparison family has 18 tests; BH q<=0.05: 0; Holm p<=0.05: 0. Verdict: **NO EDGE**. A positive forward-sample result alone cannot pass the full-season gate, and the requested cross-sport replication is unavailable.

## Five-line verified summary
1. NCAAB panel: 18,948 unique games; exact closing spreads and halftime margins verified.
2. F1/F2/F3 chronological underdog-leading evaluations had zero gid overlap and excluded Nov 28-29.
3. Nonlinear underdog model and FBQ-224 linear diffusion were scored with date/game clustered B=1000 intervals.
4. NBA game-halftime and 1H shooting-luck fields were unavailable; stored FBQ-224 forward asks are secondary only.
5. Verdict: **NO EDGE**; no deployable fix or cross-sport replication is established.
