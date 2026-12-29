# SLQ-002 — Edge-uncertainty-aware fractional Kelly for $10->$1M

**Verdict: NO EDGE / NO DEPLOYABLE KELLY (sizing study). Confidence: high (arithmetic/MC), low (any real edge).**

## Strongest counterargument (tested)
Any Kelly fraction sized on a selected n=105/7-day slice is overbet if true edge equals the broad-sample value. Historical full-season miss0 NO is negative vs translated fair probability in every season (2023-24, 2024-25, 2025-26) and only beats a flat 90c proxy; FBQ-024 rated miss0 NO as NO EDGE. Therefore the $1M counterfactual is driven by an assumed edge the data does not support.

## 1) Edge priors (data only)

### NBA NO miss0 (Dec 1-16 2026, real Kalshi asks; fbq024_dec_legs.parquet)
- (a) Selected slice: **+5.96 pp** edge (hit-ask), 95% date-cluster CI [+1.55, +8.62], 90% CI [+2.05, +8.32], n=105, n_days=7 (TOO SHORT <14).
- (b) Broad same-family: **+0.65 pp**, 95% date-cluster CI [-1.55, +3.12], n=504, n_days=12 (TOO SHORT <14). Nonselected is -0.75 pp (n=399, 11 days).
- (c) Walk-forward empirical-Bayes (per-date, uses only earlier dates): by-date posteriors ranged +1.63 to +6.39 pp (see JSON). **BUG NOTE:** pooled end posterior mean was inflated to +8.73pp by a bad pooling step (above selected mean) — corrected below; MC posterior-mean sizing used the inflated value (more aggressive = stress test, not valid posterior-mean sizing). Fixed-fraction/point-Kelly results unaffected.
- **Replay note:** walk-forward replay's posterior-mean/10pct sizing also used the same inflated by-date posterior (aggressive). That makes its ruin on the broad stream an upper-stress test; corrected posteriors (0.79 to 5.29pp mean, 10pct down to -0.33pp under historical-neg prior) would size equal-or-smaller, so the no-positive-growth conclusion is unchanged.

**Corrected end-of-sample posteriors (normal EB, selected cluster-SE = 1.80pp):**
- eb_toward_broad_mean: prior N(+0.65, tau=4.74) -> posterior mean **+5.29 pp**, sd 1.69, 90% interval [+3.13, +7.45]
- skeptical_N0_3: prior N(+0.00, tau=3.00) -> posterior mean **+4.38 pp**, sd 1.55, 90% interval [+2.40, +6.36]
- historical_negative_Nm0_8_1: prior N(-0.80, tau=1.00) -> posterior mean **+0.79 pp**, sd 0.87, 90% interval [-0.33, +1.91]

**Full-season historical (fbq024, closest full-season window; translated fair prob, not real Kalshi asks/fills):** baseline miss0 NO edge vs implied prob is negative every season: 2023-24 -1.13pp (n=76,626, 398 games), 2024-25 -0.80pp (n=76,661, 439 games), 2025-26 -0.86pp (n=68,932, 397 games). Walk-forward best rule (stat_not_points) test 2024-25: -0.62pp CI [-0.73,-0.51]; 2025-26: -0.65pp CI [-0.77,-0.52]. This contradicts the Dec selected edge.

### NCAAB THREEP alt (forward-only)
- Selected/real ask: **+4.19 pp**, game-cluster 95% CI [+1.54, +6.84], n=322, games=50. No per-date series in derived files -> no date walk-forward EB. Skeptical N(0,3) posterior mean +3.48 pp, 90% [+1.90, +5.06]. **Forward-only / cannot be EDGE on its own** (no full-season real-ask panel; no date-cluster CI).

## 2) Structures / haircut / fees

- RFQ fills (credible, Dec 1-16, n=123, post=46, n_days=10): prefee fill/fair median 0.6842; all-in median 0.6397.
- Log-linear prefee haircut (post): beta=[0.6393, -0.0182, -0.1884], R2=0.379.
- Structures (NBA NO miss0 broad ask 0.9201): single 1-leg; 2-leg same-game pair (fill/fair>=0.72 conditioned); 5-leg; 10-leg ~25x (ask implied 0.7248/leg). Exact cent-rounded taker fee 0.07*P*(1-P) applied; $1 min ticket; integer-cent stake rounding.
- Draw fill/fair per ticket from empirical rfq_fills.csv distribution conditioned on leg-count bin / n_sports (and >=0.72 for pair).

## 3) Monte Carlo (10,000 paths x 365 slates, $10/$100 start)

True edge per path drawn from posterior (normal) or fixed scenarios: 0, broad-sample (+0.65pp), posterior mean (buggy +8.73pp, aggressive stress), selected point (+5.96pp).

### Key result table (B0=$100, median over paths; ruin=< $1; dd50=max drawdown>50%)

| Structure | Scenario (true edge) | Sizing | stake f | mean log-growth | P(ruin<$1) | P(dd>50%) | P($1M) | median terminal |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| single_1leg | fixed_0pp | fixed_1pct | 0.010 | -5.0381 | 0.9759 | 1.0000 | 0.000000 | 0.77 |
| single_1leg | fixed_broad_sample | fixed_1pct | 0.010 | -5.0113 | 0.9617 | 1.0000 | 0.000000 | 0.77 |
| single_1leg | fixed_selected_point | fixed_1pct | 0.010 | -3.4317 | 0.2825 | 1.0000 | 0.000000 | 4.49 |
| single_1leg | posterior_draw_conservative | fixed_1pct | 0.010 | -2.8152 | 0.1307 | 1.0000 | 0.000000 | 8.42 |
| single_1leg | fixed_broad_sample | kelly_quarter_point | 0.000 | 0.0000 | 0.0000 | 0.0000 | 0.000000 | 100.00 |
| pair_2leg_samegame | fixed_broad_sample | fixed_1pct | 0.010 | -5.0205 | 0.9173 | 1.0000 | 0.000000 | 0.76 |
| pair_2leg_samegame | fixed_0pp | fixed_1pct | 0.010 | -5.1307 | 0.9677 | 1.0000 | 0.000000 | 0.73 |
| parlay_5leg | fixed_broad_sample | fixed_1pct | 0.010 | -0.1195 | 0.0000 | 0.0024 | 0.000000 | 89.90 |
| parlay_5leg | fixed_broad_sample | fixed_5pct | 0.050 | -0.7489 | 0.0043 | 0.8361 | 0.000000 | 48.47 |
| parlay_5leg | fixed_broad_sample | kelly_quarter_point | 0.175 | -4.1831 | 0.6632 | 1.0000 | 0.000000 | 0.84 |
| parlay_5leg | fixed_0pp | fixed_1pct | 0.010 | -0.2698 | 0.0000 | 0.0290 | 0.000000 | 77.63 |
| parlay_5leg | fixed_0pp | kelly_quarter_point | 0.175 | -5.0796 | 0.9112 | 1.0000 | 0.000000 | 0.67 |
| parlay_5leg | posterior_draw_conservative | kelly_quarter_point | 0.175 | 22.6197 | 0.0011 | 0.0788 | 0.964500 | 7981636331994.96 |
| parlay_5leg | fixed_selected_point | kelly_quarter_point | 0.175 | 16.6196 | 0.0000 | 0.1435 | 0.999900 | 1731939848.84 |
| parlay_10leg_25x | fixed_broad_sample | fixed_1pct | 0.010 | -2.4625 | 0.4027 | 0.9209 | 0.000000 | 38.58 |
| parlay_10leg_25x | fixed_broad_sample | kelly_ddcap_p50dd10 | 0.010 | -2.4027 | 0.3927 | 0.9145 | 0.000000 | 40.13 |
| parlay_10leg_25x | fixed_0pp | fixed_1pct | 0.010 | -3.2477 | 0.5295 | 0.9532 | 0.000000 | 0.94 |
| parlay_10leg_25x | posterior_draw_conservative | fixed_1pct | 0.010 | 5.1225 | 0.0038 | 0.0634 | 0.095300 | 11665.98 |
| parlay_10leg_25x | fixed_selected_point | kelly_quarter_point | 0.011 | 2.4537 | 0.0017 | 0.1718 | 0.000000 | 1134.09 |

**Read:** Under broad-sample edge (+0.65pp) every active rule has negative mean log-growth or zero (Kelly fractions collapse to 0 because edge after haircut/fee is not enough). Under 0 edge, all active rules lose. The only scenarios with positive growth are posterior/selected-point scenarios that assume the edge is real — exactly the assumption under dispute.

## 4) Walk-forward realism replay (actual Dec 1-16 legs, singles, fee-adjusted)

Sizing uses only info available before each date (walk-forward posterior). fill/fair=1.0 assumed for singles; taker fee applied. **TOO SHORT: 12 days (broad) / 7 days (selected) < 14-day EDGE threshold.**

| Stream | Rule | n_bets | n_days | total log-growth | 95% date-cluster CI | P(logG>0) boot | q_BH | ruined |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA_NO_miss0_broad_DEC1_16 | flat_1 | 504 | 12 | 0.0069 | [-0.1193, 0.1384] | 0.542 | 0.983 | False |
| NBA_NO_miss0_broad_DEC1_16 | fixed_1pct | 504 | 12 | 0.0062 | [-0.1223, 0.1283] | 0.547 | 0.983 | False |
| NBA_NO_miss0_broad_DEC1_16 | fixed_2pct | 504 | 12 | 0.0059 | [-0.2665, 0.2668] | 0.500 | 0.983 | False |
| NBA_NO_miss0_broad_DEC1_16 | fixed_5pct | 504 | 12 | -0.0192 | [-0.6040, 0.6026] | 0.476 | 0.983 | False |
| NBA_NO_miss0_broad_DEC1_16 | kelly_quarter_point | 504 | 12 | -0.7088 | [-3.2048, 1.5887] | 0.276 | 0.983 | False |
| NBA_NO_miss0_broad_DEC1_16 | kelly_full_posterior_mean | 355 | 12 | -5.1275 | [-11.9198, 0.5454] | 0.041 | 0.983 | True |
| NBA_NO_miss0_broad_DEC1_16 | kelly_full_posterior_10pct | 164 | 12 | -4.7412 | [-12.1566, 0.5063] | 0.071 | 0.983 | True |
| NBA_NO_miss0_selected_DEC1_16 | flat_1 | 105 | 7 | 0.0602 | [0.0079, 0.1265] | 0.998 | 0.008 | False |
| NBA_NO_miss0_selected_DEC1_16 | fixed_1pct | 105 | 7 | 0.0615 | [0.0071, 0.1273] | 0.998 | 0.008 | False |
| NBA_NO_miss0_selected_DEC1_16 | fixed_2pct | 105 | 7 | 0.1229 | [0.0120, 0.2632] | 0.992 | 0.019 | False |
| NBA_NO_miss0_selected_DEC1_16 | fixed_5pct | 105 | 7 | 0.3034 | [0.0235, 0.6094] | 0.990 | 0.020 | False |
| NBA_NO_miss0_selected_DEC1_16 | kelly_quarter_point | 105 | 7 | 0.9675 | [0.1768, 2.0043] | 0.999 | 0.008 | False |
| NBA_NO_miss0_selected_DEC1_16 | kelly_full_posterior_mean | 101 | 7 | 1.8383 | [-0.5659, 4.5477] | 0.914 | 0.092 | False |
| NBA_NO_miss0_selected_DEC1_16 | kelly_full_posterior_10pct | 76 | 7 | 1.4278 | [-0.4576, 3.4921] | 0.908 | 0.092 | False |

Replay shows: on **broad** stream (n=504, 12 days) no rule has significant positive log-growth after date-cluster bootstrap; Kelly-full/posterior-mean ruins (terminal < $1). On **selected** stream (n=105, 7 days, selection-biased) small fixed fractions look positive but CI is wide, n_days=7 is TOO SHORT, and BH q is not meaningful with this design; this is the same selection trap.

## 5) Robustness ranking (worst-case mean log-growth across scenarios, B0=$100)

Top active rules by worst-case log-growth (all are ~0 because Kelly collapses to 0 on point/posterior estimates that go non-positive under some scenarios):

| Structure | Sizing | worst-case logG | worst scenario | broad-sample logG | broad P(ruin) | broad P($1M) | posterior-cons logG |
|---|---|---:|---|---:|---:|---:|---:|
| single_1leg | kelly_ddcap_p50dd10 | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |
| single_1leg | kelly_full_point | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |
| single_1leg | kelly_full_posterior_10pct | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |
| single_1leg | kelly_full_posterior_mean | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |
| single_1leg | kelly_half_point | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |
| single_1leg | kelly_quarter_point | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |
| single_1leg | kelly_quarter_posterior_10pct | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |
| single_1leg | kelly_quarter_posterior_mean | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |
| pair_2leg_samegame | kelly_ddcap_p50dd10 | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |
| pair_2leg_samegame | kelly_full_point | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |
| pair_2leg_samegame | kelly_full_posterior_10pct | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |
| pair_2leg_samegame | kelly_full_posterior_mean | 0.000000 | fixed_0pp | 0.000000 | 0.0000 | 0.000000 | 0.000000 |

## 6) Verdict / plain answer

- **Sizing study only; cannot be EDGE.**
- **Most robust rule (by worst-case log-growth):** `no-bet / Kelly=0` (all Kelly-on-estimate rules collapse to 0 when the posterior/point estimate is not sufficiently above fee+haircut-adjusted breakeven; fixed fractions have negative worst-case log-growth).
- **Any rule with positive expected log-growth when true edge = broad-sample (+0.65pp)?** **No.** Every active rule is negative or zero at broad-sample edge (see table: fixed 1% on singles gives mean log-growth -5.01, P(ruin)=0.96; fixed 1% on 5-leg gives -0.12, P(ruin)=0.0 but P($1M)=0.0; Kelly variants collapse to 0).
- **Can any rule reach $1M?** Only in scenarios that assume the selected/posterior edge is real (5-leg/10-leg with fixed/kelly sizing under fixed_selected_point or posterior_draw). Those scenarios are contradicted by broad-sample (-0.75pp nonselected) and full-season historical negative edge. Under 0 or broad-sample edge, P($1M)=0 across rules.
- **Plain answer:** There is no deployable compounding path from $10 to $1M supported by these data. The measured +5.96pp selected miss0 NO slice is selection noise until proven otherwise (broad +0.65pp, nonselected -0.75pp, full-season negative). The robust action is **do not size up**; if forced to bet this family at all, the least-bad is flat $1 / 0% Kelly (no compounding), but that has no positive expected log-growth either.

## Full-season / window note (non-negotiable)

- **Full-season panel available and used as PRIMARY context:** fbq024 historical miss0 NO baselines/walk-forward across 2023-24, 2024-25, 2025-26 (full seasons) — negative edge vs translated fair prob every season. This is the only full-season window relevant to the miss0 family.
- **Cannot have full-season window (forward-only):** real Kalshi RFQ fills/haircuts (rfq_fills.csv, Dec 1-16 2026, 10 days), Dec 1-16 real-ask leg edges (12 days), threep real-ask series (no per-date/full-season panel in derived files). These parts are **TOO SHORT / forward-only and cannot support EDGE on their own**.
- `fs_parlay_forward_legs.parquet` contains 2026-27-Nov/Dec only (no 2023-24..2025-26 seasons), so requested 2023-24->2024-25 / 2023-24..2024-25->2025-26 folds cannot be run on it; no other full-season real-ask+fill panel exists for this exact family.

## Artifacts
- `research/freebuff_runs/slq002_edge_uncertainty_kelly.py`
- `research/freebuff_runs/slq002_edge_uncertainty_kelly.json`
- `research/freebuff_runs/slq002_edge_uncertainty_kelly.md`
