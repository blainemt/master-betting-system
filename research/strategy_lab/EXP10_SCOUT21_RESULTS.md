# Exp 10: scout-2026-11-29-21 / Glush SSRN 7530258 prop reliability (PAPER ONLY; no ±5 pp shrink applied)
Run Sun Nov 29 2026 ~2:40 AM PT. Script `exp10_scout21_props.py`; output `exp10_scout21_results.json`.

## Verdict: REJECTED for our markets as stated. No reverse favourite-longshot tilt at 70-80% or 75%+ on Kalshi props; the real miscalibration at 75%+ is OUR MODEL, not the market. Confidence: moderate (market side), moderate (model overconfidence at 75%+), low for anything NFL-specific (14 games).
**Strongest counter to the scout item:** on 25,805 Kalshi prop markets with both sides quoted, the de-vigged favourite hits **more** than priced at 70-80% (+1.14 pts, game CI [+0.18, +2.10]) and at 75%+ (+0.98 [+0.16, +1.79]), the opposite sign to the claimed -2 to -5 pts. The NBA book panel says the same in the band it can test.

## Data check (done first)
- `research/book_evolution/data/props_panel.parquet`: NBA only, 4 markets (points/rebounds/assists/threes), 13 US books (BetMGM, William Hill, DraftKings, BetOnline, FanDuel, …), 2023-10-24 .. 2026-04-12 (seasons 2023-24, 2024-25, 2025-26), main lines only, snapshot ~9 min pre-tip. Not 2021-25, not Kalshi, not 5 sports, no model %. After last-snapshot-per-book and consensus: 117,344 props, median 3 books, median overround 1.068. Favourite ≥70%: 1.44% of props; ≥75%: **0.19%** (181 train, 44 holdout) — too thin for a 75%+ claim.
- Kalshi paper-trial leg_grades (Nov 6-27; NBA/NHL/NFL props; ask = ~11 AM PT build snapshot, not close): 25,805 prop tickers with both YES and NO asks; de-vig = yes_ask/(yes_ask+no_ask), median overround 1.02; favourite side analysed; model_p present.
- The paper itself (per Scout) does not report a 75%+ prop band; nothing here tests the paper's 30-40% claim on Kalshi longshots.

## (A) Kalshi paper trial, favourite side, hit − p, game-clustered 95% CI (261 games)
| p source | .50-.70 | .70-.80 | .75+ | .80+ |
|---|---|---|---|---|
| de-vigged ask | -0.11 [-0.93, +0.69] n=12,450 | **+1.14 [+0.18, +2.10]** n=6,861 | **+0.98 [+0.16, +1.79]** n=10,208 | +1.01 [+0.03, +2.01] |
| raw ask | -1.90 [-2.77, -1.07] | -1.00 [-2.03, -0.01] | -1.45 [-2.20, -0.75] | -1.36 |
| our model_p | **+2.49 [+1.58, +3.42]** | +0.56 [-0.56, +1.64] | **-2.41 [-3.46, -1.46]** n=10,100 | **-3.67 [-4.98, -2.44]** |
(pts). Raw ask below hit everywhere = half-spread/vig. Model: underconfident in the middle, overconfident at the top.
- **Chrono (early ≤ Nov 20 / late Nov 21-27):** de-vig 75+ +0.79 [-0.19, +1.73] / +1.27 [-0.10, +2.67]; model 75+ -2.61 [-3.94, -1.35] / -2.11 [-3.86, -0.44]. Signs stable across both halves.
- **By sport, 75%+:** de-vig NBA +0.87 [-0.01, +1.77] (n 8,153); NHL +2.25 [+0.22, +4.25] (n 1,257); NFL +0.09 [-3.58, +3.40] (n 798, 14 games). Model NBA -1.57 [-2.62, -0.52]; NHL -1.13 [-3.17, +0.98]; **NFL -11.33 [-15.85, -7.43]** (n 930, mean model p .880 vs hit .767; early -12.37, late -10.62, 5 and 9 games).
- 70-80% by sport (de-vig): NBA +1.29 [+0.31, +2.36]; NHL +1.64 [-1.88, +5.07]; NFL -1.24 [-4.72, +2.44].

## (B) NBA book panel, consensus de-vig, favourite side; train 2023-24+2024-25, holdout 2025-26
| band | train | holdout 2025-26 |
|---|---|---|
| .50-.70 | +0.41 [+0.11, +0.72] n=72,853 | +1.05 [+0.63, +1.48] n=42,803 |
| .70-.80 | -0.24 [-2.78, +2.12] n=1,324 | -0.22 [-5.20, +4.42] n=344 |
| .75+ | +0.99 [-4.90, +6.92] n=181 | +2.50 [-9.98, +13.82] n=44 |
Fine holdout bins .55-.60 +1.42 [+0.57, +2.30], .65-.70 **+2.51 [+1.47, +3.51]** — favourites over-perform, not under-perform. It is an over/under asymmetry: under-favourites +2.21 (train) / +2.21 (holdout), over-favourites -1.61 / -0.98, all CIs excluding 0. That is the known "overs are over-bet" pattern, not a favourite-longshot tilt.

## What this means
- Do **not** shrink Kalshi prop prices toward 50% at 70%+: the de-vigged market is, if anything, slightly under-confident there.
- Our model_p at ≥75% on props is over-confident by ~2.4 pts pooled and ~11 pts on NFL props (paper-trial model; I have not verified it is the same model as the `paper_model_p` frozen in IDEA-28). This belongs to Model Researcher's calibration queue, not to a scout-style market shrink.
- Nothing promoted; no builder change.
