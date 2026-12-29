# Edge R11 results — 2026-10-31

Median-price ROI FDR survivors: R11-05. Historical GO: none. No promotion; all R11 flags OFF.

Six zero-hurdle projection hypotheses preregistered in **33b0445** before feature construction/fitting/testing. One mechanism across NBA points/rebounds/assists/threes and NHL points/SOG. R2 explicitly excluded zero inflation; this tests played zero-stat frequency conditional on an otherwise identical NB projection, rather than retesting menu/clock/form/dispersion selectors.

Fit only season-start2023/2024; completed2025 chronological OOS. Earlier-day last25 played appearances (minimum10) supply NB mean and zero count. Earlier training-season league mean/dispersion priors; the candidate adds a shrinkage zero-hurdle contrast to an NB-augmented market-logit model. Both fixed ridge20 with training-only scaling. No holdout refit or threshold search. Training feature priors use the training cohort jointly; training rows are not OOF predictions. Historical seasons have been exposed before: this is not fresh blind confirmation.

Actual lower observed median sportsbook prices at the original modal half strike, >=2 books >=5min before start, median paired no-vig benchmark; no synthetic payouts or best-book optimization. One fixed policy: maximum candidate EV side, EV>=3% and book-probability gap>=3pp. Missing/invalid history abstains. Hurdle rescales the unchanged positive NB tail and changes the unconditional mean; no mean-preserving or causal participation claim.

Exactly24 endpoints, one BH q=.10 family;9999 whole-game PCG64 draws, ratio of sampled sums/counts, centered one-sided p and marginal95%CIs. Empty/<30-game/constant endpoints retain p=1. Fixed-fit inference omits training uncertainty.

| ID | Market | Train n/g | OOS n/g | Bets/g | W–L | Median ROI [95% CI] | ROI p/q | Incremental LL / q |
|---|---|---|---|---|---|---|---|---|
| R11-01 | basketball_nba player_points | 11653/801 | 6190/426 | 0/0 | 0–0 | NA [NA, NA] | 1.0000/1.0000 | -0.000055 / 1.0000 |
| R11-02 | basketball_nba player_rebounds | 11593/799 | 5930/425 | 253/157 | 123–130 | -0.057958 [-0.175976, +0.066374] | 0.8225/1.0000 | -0.000310 / 1.0000 |
| R11-03 | basketball_nba player_assists | 9344/799 | 4862/424 | 0/0 | 0–0 | NA [NA, NA] | 1.0000/1.0000 | -0.000090 / 1.0000 |
| R11-04 | basketball_nba player_threes | 10465/800 | 5125/425 | 0/0 | 0–0 | NA [NA, NA] | 1.0000/1.0000 | +0.000052 / 0.4992 |
| R11-05 | icehockey_nhl player_points | 2839/188 | 1474/92 | 67/48 | 52–15 | +0.187470 [+0.019875, +0.340736] | 0.0067/0.0804 | -0.000021 / 0.9711 |
| R11-06 | icehockey_nhl player_shots_on_goal | 2611/189 | 1345/92 | 99/60 | 56–43 | +0.194132 [-0.007300, +0.387466] | 0.0247/0.1976 | +0.000006 / 0.8764 |

A=LL(median no-vig)−LL(candidate); B=LL(NB baseline)−LL(candidate); C=median-price ROI; D=Brier(NB baseline)−Brier(candidate). Positive favors candidate.

| ID | Endpoint | N/g | Effect [95% CI] | p/q | State |
|---|---|---|---|---|---|
| R11-01 | A | 6190/426 | -0.000309 [-0.001278, +0.000648] | 0.7394/1.0000 | measured |
| R11-01 | B | 6190/426 | -0.000055 [-0.000171, +0.000062] | 0.8208/1.0000 | measured |
| R11-01 | C | 0/0 | NA [NA, NA] | 1.0000/1.0000 | empty |
| R11-01 | D | 6190/426 | -0.000027 [-0.000086, +0.000031] | 0.8125/1.0000 | measured |
| R11-02 | A | 5930/425 | +0.000287 [-0.001068, +0.001590] | 0.3304/0.8764 | measured |
| R11-02 | B | 5930/425 | -0.000310 [-0.000727, +0.000110] | 0.9269/1.0000 | measured |
| R11-02 | C | 253/157 | -0.057958 [-0.175976, +0.066374] | 0.8225/1.0000 | measured |
| R11-02 | D | 5930/425 | -0.000150 [-0.000356, +0.000055] | 0.9245/1.0000 | measured |
| R11-03 | A | 4862/424 | +0.000312 [-0.000571, +0.001186] | 0.2477/0.7431 | measured |
| R11-03 | B | 4862/424 | -0.000090 [-0.000358, +0.000176] | 0.7427/1.0000 | measured |
| R11-03 | C | 0/0 | NA [NA, NA] | 1.0000/1.0000 | empty |
| R11-03 | D | 4862/424 | -0.000044 [-0.000176, +0.000090] | 0.7422/1.0000 | measured |
| R11-04 | A | 5125/425 | +0.000901 [-0.000145, +0.001950] | 0.0459/0.2754 | measured |
| R11-04 | B | 5125/425 | +0.000052 [-0.000047, +0.000148] | 0.1456/0.4992 | measured |
| R11-04 | C | 0/0 | NA [NA, NA] | 1.0000/1.0000 | empty |
| R11-04 | D | 5125/425 | +0.000026 [-0.000019, +0.000071] | 0.1364/0.4992 | measured |
| R11-05 | A | 1474/92 | +0.003842 [+0.001364, +0.006277] | 0.0009/0.0216 | measured |
| R11-05 | B | 1474/92 | -0.000021 [-0.000765, +0.000745] | 0.5232/0.9711 | measured |
| R11-05 | C | 67/48 | +0.187470 [+0.019875, +0.340736] | 0.0067/0.0804 | measured |
| R11-05 | D | 1474/92 | -0.000013 [-0.000375, +0.000353] | 0.5260/0.9711 | measured |
| R11-06 | A | 1345/92 | +0.001638 [-0.000866, +0.004056] | 0.0934/0.4483 | measured |
| R11-06 | B | 1345/92 | +0.000006 [-0.000043, +0.000055] | 0.3982/0.8764 | measured |
| R11-06 | C | 99/60 | +0.194132 [-0.007300, +0.387466] | 0.0247/0.1976 | measured |
| R11-06 | D | 1345/92 | +0.000003 [-0.000021, +0.000027] | 0.4017/0.8764 | measured |

All positive FDR endpoints: [{"hypothesis": "R11-05", "endpoint": "A", "n": 1474, "games": 92, "effect": 0.0038424869394787786, "ci": [0.0013636214194268892, 0.0062774128964362165], "p": 0.0009, "reason": "measured", "seed": 20261602, "q": 0.0216}, {"hypothesis": "R11-05", "endpoint": "C", "n": 67, "games": 48, "effect": 0.1874704613439807, "ci": [0.01987472292792534, 0.3407356997084543], "p": 0.0067, "reason": "measured", "seed": 20261604, "q": 0.0804}].

NHL points overlap with prior selected families: {"R7": {"r11": 67, "prior": 66, "intersection": 66, "r11_only": 1, "prior_only": 0}, "R8": {"r11": 67, "prior": 66, "intersection": 66, "r11_only": 1, "prior_only": 0}, "R10": {"r11": 67, "prior": 66, "intersection": 66, "r11_only": 1, "prior_only": 0}, "matched_NB_baseline_descriptive": {"candidate": 67, "base": 66, "intersection": 66, "candidate_only": 1, "base_only": 0, "base_roi": 0.20546243803101072}}. All66 prior R7/R8/R10 bets recur, plus one additional already-exposed historical bet. This is not independent replication or67 new bets; zero-hurdle incremental LL/Brier fails.

GO requires >=200 bets/100 selected games and all four endpoints passing FDR with lower CIs>0, plus prospective frozen replication. Promotion additionally needs timestamp-safe paired CURRENT LIVE forecasts and nonworsening calibration/selector evidence. Archived current-live forecasts are unavailable here; the NB baseline is not the serving incumbent. No reconstruction with hindsight. Single archived pregame snapshots are closing proxies, not measured entry-to-close CLV. No live model/selector/flag changed.

Frozen R5/R7/R8 family forward audit: 0 entries, 0 settled bets, 0 selected games, 0 new grades, profit 0 units, ROI undefined. Status WAITING_FUTURE_CAPTURES. Three completed Oct30 games are cached; no completed Oct31 boxes found at audit. Outcomes cannot backfill missing pregame receipts. The historical66 bets/47games/52–14/ROI+20.546% family remains exposed evidence; R10's repetition adds no new bets. No refit or interim significance test. Formal forward review waits for200 settled bets/100games. Operator needs to ensure explicit frozen pregame captures occur; this round adds no scheduler or capture hook.

State review: Oct31 paper-angle review promotes nothing; NHL early-SOG ROI−22.25%, NFL residual30 outcomes, NHL B2B15. Current pick scorecard ROI CI spans zero; real same-line closing comparison−0.63pp, and blend-versus-market forward LL CI spans zero. News lags are observations without a qualifying frozen-bet GO. Outside models lack a certified forward GO. Matchup FINAL_REPORT promotes nothing; gap register still has current-incumbent/as-of, source and selector-certification gaps. Existing Oct31 blend refit and previously promoted NHL missing-split-TOI fallback remain separate from this experiment.

Audit PASS: 73431 quote/history receipts, 24926 OOS forecasts, all24 endpoints/BH. Independent validator reconstructs complete last25 histories and training priors from raw boxes, zero-hurdle features, forecast coefficients, prices/policy/profits and inference. feature_source_manifest.json fingerprints all outcome and feature/league-prior boxes, including unquoted appearances; results_r11.json retains target-source hashes, coverage, exclusions, split dates and parameters. Raw box retrieval vintage is not certified, so prior-game availability is an assumption, not an ingestion-time certificate.

Reproduce: OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r11_run.py; then r11_validate.py and r11_report.py. Zero network/Odds API calls/spend, no credit-floor call needed. Shared SQLite read-only; no frozen pick lists/real bets/placement/live code or scheduled-job outputs changed. Full-suite outcome and local commits: run STATUS.md. No push.
