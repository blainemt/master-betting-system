# FBQ-257 — Hierarchical Empirical-Bayes ZINB player-shape study

## Executive result

**NO EDGE** under the available-input gate. The supplied files support a market-mean-anchored historical evaluation for NBA 3PM. NHL historical player-prop main lines are absent from `fs_nhl_dataset.parquet`; the specified player-box parquet files are not present, and the forward quote panel has no NHL SOG legs or NHL goals alternate rungs. NHL outcome results below are therefore explicitly exploratory and cannot satisfy the market-anchored gate.

No SQLite database was opened. Only `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, and `fs_parlay_forward_legs.parquet` were used. No prediction dump or large intermediate file was written.

## Data verification and limits

- NBA 3PM input: 17,073 player-mainline rows across {'2023-24': 5718, '2024-25': 5871, '2025-26': 5484}; verified actual, main line, no-vig over probability, player position/archetype, game/date, alt line outcomes, and translated rung price fields.
- NHL player-game panel: 158,849 rows across {'2023-24': 46753, '2024-25': 46721, '2025-26': 46295, '2026-27': 19080}; verified outcomes and strictly-prior rate/TOI inputs, but no player SOG/goals market line or over price.
- `data/player_box_2023.parquet` through `data/player_box_2027.parquet`: all five exact paths were absent.
- Dec 1–16 forward panel coverage: 1928 NBA threes legs; 0 NHL SOG legs; 0 NHL goals rows with `alt_dist>0`.
- NBA historical alt-rung prices in the base panel are `p_implied_*` translated probabilities, not observed executable alt asks. Historical ROI is a fee-adjusted proxy diagnostic only.

## Model and evaluation

For each training fold, the NBA mean anchor is the Poisson mean inverted from `nv_over` at the main line. Player-specific `(pi, alpha)` are fit by ZINB likelihood with unconditional count mean fixed to that anchor, then shrunk toward position × archetype × training-volume-tier priors: `w=n/(n+k0)`, `k0=10`, linear shrinkage for `pi`, log-scale shrinkage for `alpha`. The global NB2 comparison estimates one training-only dispersion with `pi=0`; market-Poisson uses the same mean anchor. Test folds have zero `gid` overlap.
- NBA primary rungs: exact 3.5, 4.5, 5.5 strikes for YES/NO where the verified panel contains them; one contract-side row per line, outcomes checked against raw `actual`.
- NHL exploratory rungs: SOG 3.5+/4.5+ and goals 1.5+, both sides; all three models use the same `stat_rate60_prior × toi_prior/60` mean. This is not a market anchor and is excluded from the deployable-fix gate.
- Metrics: Brier, log-loss, tail ECE (tail probabilities defined by the common reference being ≤0.20 or ≥0.80; fixed 10%-wide tail bins), and game/date clustered 95% bootstrap intervals with B=1,000. BH and Holm corrections cover all valid comparisons and ROI tests emitted by this run.
- Fee formula: `ceil(rate × p × (1-p) × 100)/100`, rate 0.07 taker and 0.0175 maker. Historical proxy ROI assumes every selected contract fills; maker rows are mechanical fee stress tests, not fill-adjusted results.

## Market-anchored NBA 3PM primary results

| Fold | Rows | EB-ZINB Brier | Poisson Brier | global NB2 Brier | EB-ZINB tail ECE | Poisson tail ECE | global NB2 tail ECE |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA_2024-25 | 17,180 | 0.05338 | 0.05335 | 0.05333 | 0.00263 | 0.00603 | 0.00101 |
- NBA_2024-25 EB-ZINB − poisson brier, date-clustered: +0.004%; CI [-0.013%, +0.019%], BH q=0.7465.
- NBA_2024-25 EB-ZINB − poisson tail_ece, date-clustered: -0.340%; CI [-0.828%, +0.445%], BH q=0.5638.
- NBA_2024-25 EB-ZINB − global_nb2 brier, date-clustered: +0.006%; CI [-0.006%, +0.018%], BH q=0.4304.
- NBA_2024-25 EB-ZINB − global_nb2 tail_ece, date-clustered: +0.162%; CI [-0.167%, +0.217%], BH q=0.6007.
| NBA_2025-26 | 16,158 | 0.05612 | 0.05599 | 0.05596 | 0.00513 | 0.00797 | 0.00396 |
- NBA_2025-26 EB-ZINB − poisson brier, date-clustered: +0.013%; CI [-0.003%, +0.029%], BH q=0.1562.
- NBA_2025-26 EB-ZINB − poisson tail_ece, date-clustered: -0.284%; CI [-0.662%, +0.051%], BH q=0.1696.
- NBA_2025-26 EB-ZINB − global_nb2 brier, date-clustered: +0.017%; CI [+0.005%, +0.028%], BH q=0.0064.
- NBA_2025-26 EB-ZINB − global_nb2 tail_ece, date-clustered: +0.117%; CI [-0.085%, +0.249%], BH q=0.3708.

Coverage check: the supplied historical panel has 47 YES rows at 3.5, 0 at 4.5, and 0 at 5.5 across F1/F2; high-YES inference is therefore very sparse/unavailable above 3.5. The NO side has substantially larger support. All rung-specific counts and metrics are in JSON.
Rung/side-specific metrics and all game/date confidence intervals are in the JSON `folds` section. Historical proxy ROI by fold, model, and fee stress is also recorded there.

## NHL outcome-only sensitivity (not market-anchored)

The following fold entries use prior-season player rate × TOI means; their Poisson comparator is not market-implied. They are descriptive shape checks only and do not test the objective's pure market-tail-shape hypothesis:

| Fold | N | Rung/side rows | EB-ZINB Brier | prior-mean Poisson Brier | global NB2 Brier |
|---|---|---:|---:|---:|---:|
| NHL_SOG_2024-25 | 186,884 | 186,884 | 0.06383 | 0.06330 | 0.06344 |
| NHL_SOG_2025-26 | 185,180 | 185,180 | 0.06194 | 0.06140 | 0.06159 |
| NHL_SOG_2026-27 | 76,320 | 76,320 | 0.05811 | 0.05756 | 0.05783 |
| NHL_GOALS_2024-25 | 93,442 | 93,442 | 0.01597 | 0.01578 | 0.01585 |
| NHL_GOALS_2025-26 | 92,590 | 92,590 | 0.01707 | 0.01692 | 0.01696 |
| NHL_GOALS_2026-27 | 38,160 | 38,160 | 0.01867 | 0.01852 | 0.01856 |

## Dec 2026 zero-refit real-ask check

NBA 3PM high-alt real-ask rows joined to alt_dist=0 market-mainline anchors: 240 across 48 games/10 dates. Shape parameters were fit on 2023-24 through 2025-26 only. ROI and calibration are reported in JSON; the sample is secondary and not pooled into primary folds.
EB-ZINB taker selected 2 real-ask contracts; point ROI +11.732%. Cluster CI: date [None, None], game [None, None]; intervals are unavailable when a cluster dimension has fewer than two clusters.
The supplied Dec NHL forward panel has zero SOG legs and zero NHL goals rows with `alt_dist>0`, so NHL high-alt real-ask performance is not estimable.

## Multiple testing and gate

424 valid tests; 280 BH q≤0.05 and 0 Holm p≤0.05. Gate: `NO EDGE`. NBA market-anchored deployable-fix fold conditions: `{'2024-25|poisson|brier': False, '2024-25|poisson|tail_ece': False, '2024-25|global_nb2|brier': False, '2024-25|global_nb2|tail_ece': False, '2025-26|poisson|brier': False, '2025-26|poisson|tail_ece': False, '2025-26|global_nb2|brier': False, '2025-26|global_nb2|tail_ece': False}`.

No EDGE is claimed from proxy historical prices. A cross-sport deployment conclusion cannot be certified without historical NHL player-specific main-line prices/means and forward NHL high-alt quotes.

## Artifacts

- `fbq257_hierarchical_eb_zinb_player_shape.json`: complete folds, detailed rung/side metrics, bootstrap tests, multiplicity adjustments, and forward status.
- `fbq257_hierarchical_eb_zinb_player_shape.md`: this report.
- `fbq257_hierarchical_eb_zinb_player_shape.py`: reproducible analysis script.
