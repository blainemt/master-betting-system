# Discovery scout: 2026-12-30

Scope: research only. No bets, no live model or production changes, no queue edits.

## Gaps read from MASTER_FINDINGS.md
Current verdicts are mostly NO EDGE or INCONCLUSIVE. Open gaps: (a) real-ask calibration and time-to-expiry effects; (b) parlay joint pricing and leg-count markup on executable Kalshi prices; (c) edge-noise and winner's-curse control before any promotion.

## Fetch status
- Reddit: all seed subreddits blocked again (403 on r/algotrading top.json; prefetch 403 on r/learnmachinelearning and r/MachineLearning). No Reddit content used.
- Used pages: 5 (arXiv API x2, HN Algolia, GitHub repo search, Reddit top.json).

## Findings

1. **Time-to-expiry calibration departs near settlement; parlays overpriced by leg count.**
   Source: https://arxiv.org/abs/2607.14430 (Moshrefi, 2026-07-15; 23M Kalshi moneyline trades).
   Calibration parameters sit at reference values mid-life but depart sharply in the final ~10 minutes (step-like curve, Prelec curvature >1). Cross-game parlays are overpriced vs the product of contemporaneous leg prices, with the markup growing in leg count, even when legs are in the well-calibrated TTE regime.
   Why it matters: gap (a) and (b). Our calibration maps (FBQ-033) and parlay joint math do not condition on time to expiry. Caveat: moneyline only; our prop-leg data may behave differently.

2. **Kalshi parlay flow is concentrated in low-order parlays.**
   Source: https://arxiv.org/abs/2607.18299 (LOPMM, 2026-07-13, v3 2026-10-05). 87% of Kalshi parlay trades have <=13 legs (95% <=20). Replay of 83 NBA games: independent parlay books lose $174,050; the shared low-order design loses $31 at the same liquidity.
   Why it matters: gap (b). Supports restricting our analysis and any ticket construction to the leg counts where real liquidity and volume exist. Market-maker paper, not a bettor edge.

3. **Coherent pairwise joint model for parlay prices.**
   Source: https://arxiv.org/abs/2603.22596 (ParlayMarket, 2026-03-23, v3 2026-08-10). A pairwise exponential-family belief makes all base and parlay prices marginals of one distribution. Claims that parlay trades reduce steady-state error and that the loss scales quadratically in base events.
   Why it matters: gap (b), joint-hit modeling. Overlaps existing copula/EB queue items; keep as a theoretical cross-check, not evidence of edge. Results are on synthetic data plus historical Kalshi combo data; not independently verified.

4. **Independent corroboration of "beats Elo, not the close" on MLB.**
   Source: https://github.com/hrishikeshkochale/Dynamic-MLB-Betting-Model-Probabilistic-Sports-Forecasting-using-Market-Machine-Learning-Features (MIT; 3.3M Retrosheet PAs, 32,870 games with closing odds; last push 2026-12-08).
   Self-reported: walk-forward, calibration and EV/Kelly backtest; beats Elo but does not beat the closing line.
   Why it matters: supports our benchmark choice (closing or real ask, not Elo). Hobby repo; numbers not independently checked.

5. **Low-yield sources checked.** https://hn.algolia.com/ query "sports betting calibration" returned only arXiv 2303.06021 (already tracked; "optimize for accuracy or calibration?"). GitHub repo search returned 13 hobby repos (mostly under 10 stars). Newer repos (gafbaf-fun, aykan2004/quantbet) are logged at low signal.

## Ideas not pursued
- Reddit seed subreddits: still blocked from this box. A different access path would be needed; not attempted (no logins, no paid APIs).
- Kaggle winning solutions and quant blogs were not fetched this run due to the page budget.

## Caveats
All findings are secondary sources. The arXiv papers are unreviewed preprints. Nothing here changes production or the NO EDGE verdicts.
