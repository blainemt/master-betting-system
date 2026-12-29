# R1 — NBA/NHL Kalshi main lines (ML / spread / total), 2025-26 season: calibration vs ask and model vs ask (paper only)

PREREG `PREREG.md` (commit 93dd3b23e) + amendment A1 (3e2658453), both before scoring. Scorer `score.py` (frozen, dry-tested on synthetic outcomes, 57a1e151a/05bac08f6).
Outputs in `out/`: `results.csv` (118 formal statistics, Holm), `reliability_test.csv`, `calibrated_p.csv`, `meta.json`. Looks: 118 registered (`r1_kx_mainlines_2526_nba` / `_nhl`; both now CLOSED).
Data: 44,424 Kalshi markets fetched by public GET (hourly candle at/before ESPN scheduled start), joined to the frozen walk-forward `gamelines-rebuild-v2` model. 88,241 sides, 2,520 games.
TRAIN Oct 2025 - Jan 14 2026 (42,175 sides, 97 dates); TEST Jan 15 - Apr 16 2026 (46,066 sides, 1,187 games, 86 dates). Fresh sample (not in ledger before tonight).

## Bottom line (blunt)
1. **The model loses to the Kalshi ask on every NBA main line and adds nothing out of sample.** Model-alone minus ask Brier (TEST): NBA ML +0.022 [+0.013, +0.031], NBA spread YES +0.015 [+0.009, +0.021], NO +0.014 [+0.008, +0.020] (all Holm < 0.001); NBA totals +0.006 (CI touches 0); NHL +0.001 to +0.002 (smaller). Blend (ask + model) vs ask-only on TEST: no cell improves (all CIs include 0).
2. **Model coefficient conditional on ask (train fit):** NBA ML -0.05 [-0.54, +0.42]; NBA spread YES +0.32 [+0.06, +0.57]; NBA totals +0.12 to +0.14 (CI includes 0); NHL spread YES +0.45 [+0.12, +0.79]; NHL total YES +0.66 [+0.24, +1.03], NO +0.59 [+0.19, +0.87]. Some NHL train signal exists, but none survives Holm (best 0.06) and none improves TEST Brier. Same answer as MR-19 for props: use the ask, not the model.
3. **Model-picked "edges" lose money.** Rule "blend p - ask - fee > 0" on TEST: NBA ML -7.0c and -7.3c per $1 [about -10.8, -3.5] (Holm 0.007), NBA spread NO -6.7c [-10.3, -3.1], NBA total NO -6.1c [-10.5, -1.5]; NHL -1 to -3.6c (CIs include 0). Cells with n < 30 sides (e.g. NBA total YES, n = 2) are non-evidence; their Holm p of 0 is a degenerate-bootstrap artifact.
4. **Ask-only calibrators do not beat the raw ask in a usable way.** Train-fit logistic recalibration (C_lin) is WORSE than raw ask on TEST in NBA ML/spread YES (Holm < 0.04): the bias drifted between halves (e.g. NBA spread YES train hit-ask -4.7 pts, test +1.7). The constant offset (ask + train bias) helps only trivially (NBA ML is just the overround, ~0.4-0.6 pts per side; NBA spread NO -0.0003 Brier, Holm 0.008).
5. **NBA spread NO sides hit 3.9 pts under the ask on TEST** (-3.95 [-5.89, -2.13], 7,746 sides, Holm 0.003); NBA total NO -2.8 [-5.5, +0.2]. YES sides on the same markets were at or above the ask (spread YES +1.7, total YES +0.6). Train-half sign for spread NO was the same but smaller (-0.4).
6. **Scout #161 gate min(model, ask) >= 0.80 (TEST):** NBA n=2,586 sides / 609 games: hit 84.8% vs ask 87.2%, hit-ask -2.30 [-4.32, -0.34]; hit minus min(model, ask) +0.16 [-1.85, +2.12]. NHL n=2,270: hit 87.8% vs ask 88.5%, -0.69 [-2.12, +0.64]. The gate does not make legs beat the price; it leaves NBA main-line legs ~2 pts under the ask. Neither survives Holm.

## High-ask TEST reliability (what matters for the 80% floor), hit - ask pts [95% CI]
- NBA spread NO: .80-.825 -2.9 [-6.4, +0.5]; .825-.85 -1.3; .85-.90 -3.4 [-5.8, -1.0]; .90-.98 -2.4 [-5.1, +0.1].
- NBA total NO: .80-.90 about -4 to -4.6 (CIs include 0). NBA total YES .80-.90: +0.8 to +2.3 (include 0).
- NBA ML (either side) .90-.98: +4.7 [+0.5, +7.6] (73 games; heavy favourites slightly underpriced); .80-.85: -5.7 to -9.9 (thin, include 0).
- NHL spread/total, all bands .80-.98: within about ±5 pts of the ask; every CI includes 0.
## Caveats
Historical season; model file built later (walk-forward, not virgin); candle close is not a fill; spreads/totals are thin markets. Nothing is promoted.
Confidence: **high** that the main-line model does not beat the ask and model-selected edges lose; **moderate** on NBA spread/total NO underperforming the ask (one test half, drift between halves); **low** on any single high-ask band.
