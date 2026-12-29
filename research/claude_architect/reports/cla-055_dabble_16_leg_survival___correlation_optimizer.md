# CLA-055 — Dabble 16-leg survival and correlation optimizer (always exactly 16 legs)

Claude Architect (Worker 7), 2026-12-26 PT. Research and specification only. No production code, daemon, live SQLite database, secret or git history was touched, and no bet was placed or recommended.

**Standing rule (Blaine):** a Dabble slip is always exactly 16 legs. The optimizer below never emits a 6-, 8-, 12- or 15-leg slip. If 16 legs cannot be found under the constraints, the output is `NO_SLIP` with the reason.

**How the numbers were produced.** This runner denied `python3` and `duckdb`, so every new number was computed with inline `jq` on CSV and JSON files. Labels used below:

- **[M]** measured this session from `research/freebuff_runs/dabble_hedge_legs.csv` (711 graded slip legs, 44 slips) or `data/dabble_board/*.json` (17 public-feed snapshots, Nov 10–14).
- **[C]** computed this session from formulas (exact Poisson-binomial; game-factor Gaussian copula by 41-node quadrature). The independent-case values reproduce CLA-019's table to three figures (G(0.50) = 0.530, G(0.60) = 4.815, G(0.70) = 42.47).
- **[Q]** quoted from an existing report, with its name.
- **[P]** prior or design choice with no measurement behind it.

All graded Dabble dates through Dec 25 are **exposed** (CLA-019 §7.1). Everything measured here is diagnosis and a pilot, not out-of-sample proof. The prospective test is in §8.3.

---

## 0. Findings

1. **"Survival" has to be defined in dollars, and the definition decides the slip.** If partial tiers scale with the slip's all-hit total (CLA-019's H_prop, prior ≥ 90%), a heavily shielded slip that "survives" with 5 misses is paid a few cents. Money-back survival, P(payout ≥ stake), is then **16.2%** for 16 standard-band favourites at decimal 1.875, **10.3%** for mild shields at 1.78, and **0.7–2.6%** for heavy shields at 1.43–1.58 [C]. If partial tiers do not scale (H_top), the ranking reverses: 16.2%, 22.8%, 43–66%. One reading of a settled entry (CLA-019 ticket T01) picks the regime.
2. **Under H_prop the survival optimum and the EV optimum are the same slip:** 16 of the shortest-priced legs that still carry a 1.0x multiplier (decimal 1.875–1.95). That slip is feasible on every board snapshot on disk: 101–227 distinct players across 13–51 games sit in that band [M].
3. **Calibration is first-order; correlation is second-order for survival.** One point of true probability on every leg moves 16-leg survival by about 2.5–3.3 points and EV by about 24%. Two same-direction legs in each of 8 games at latent ρ = 0.10 move survival by +0.8 points at p = 0.563 and −0.3 points at p = 0.70 [C].
4. **The sign of the correlation effect flips.** Positive dependence widens the miss distribution. That helps when the slip's expected misses are above the paying threshold (unshielded slips, about 7.5 expected misses against 5) and hurts when they are below it (heavy shields, 4.8 against 5). A fixed "correlation penalty" is therefore wrong in one regime or the other. The optimizer scores the exact joint distribution at the pessimistic end of each correlation band instead.
5. **Opposed same-game pairs are the one structure that always costs.** Eight More/Less pairs at ρ = 0.25 cut the table value by 46% and survival by 2.2 points at p = 0.563 [C]. In the graded slips, NHL same-team pairs with one More and one Less had residual correlation −0.29 ± 0.13 (58 pairs) [M].
6. **Measured same-game dependence in delivered slips is small on average and concentrated in NHL same-direction pairs.** Pooled same-team +0.025 ± 0.066 (231 pairs), opposing teams +0.024 ± 0.063 (250), cross-game −0.019 ± 0.021 (2,365). NHL same-team Less+Less: +0.46 ± 0.15 (46 pairs; both missed 14 times against 5.8 expected) [M]. Standard errors ignore game clustering and are too small.
7. **Market price is the calibrated probability; the model adds nothing measurable.** On 293 unique recent slip legs: hit 62.8%, Dabble no-vig 63.2%, slip `p_est` 63.7%, raw model 64.8%. Legs where the model was 5–10 points above the market hit 59.0% against a market 62.8% and a model 69.6% (n = 61) [M]. This agrees with CLA-019: use q, let the model veto.
8. **Recent slips behaved like independent legs at the stated probabilities.** 18 recent 16-leg slips: 9 finished with ≤5 misses against 8.1 expected, 12 with ≤6 against 11.3, variance ratio 1.02. The October archive, built on raw model probabilities, shows 4 against 6.5 expected and a variance ratio of 1.54 [M].
9. **Timing matters through voids more than through goalie news.** A void turns a 16-pick into a 15-pick. At equal leg probability that costs 4% of table value for a standard slip and 28–44% for a heavy-shield slip [C]. A goalie swap is worth 0.5–1 point on a skater leg (CLA-013 [Q]).

**What to build:** the constrained selector in §6, run in two regimes until T01 is read, with the app-displayed total as the final arbiter of entry (CLA-019 §6.4 unchanged).

---

## 1. Evidence base

| Source | Used for | Label |
|---|---|---|
| `research/freebuff_runs/dabble_hedge_legs.csv` (711 rows; 704 win/loss; 44 slips; Oct 21–Dec 11) | Leg calibration, slip survival, pair correlation, pilot re-selection | M |
| `data/dabble_board/board_*.json` (17 snapshots, 1,113–2,304 two-sided rows each) | Price-band census, games per slate, overround | M |
| `data/dabble_payouts.json` | 16-, 15-, 14-pick Hedge tables; rules (`one_stat_per_player`, `void_reduces_leg_count`, `max_legs` 16) | Q |
| CLA-019 report | Payout law μ(d) = (d/1.875)^1.113 below 1.875; H_prop / H_top; gates G0–G5; κ = 1.37 | Q |
| CLA-002 report | Latent ρ by cell (NHL teammates same stat +0.105; NBA −0.039; cross-game ≈ 0); "marginals matter ten times more than correlations" | Q |
| CLA-013 report | Goalie confirmation timing and size of the effect | Q |

Extract written for this report: `reports/CLA-055_scripts/legs_graded.jsonl` (704 win/loss legs with `q`, `p_est`, decimal, event, team, side). The 293 "recent unique legs" are the Nov 28–Dec 11 legs with a Dabble price, one row per (date, event, player, stat, line, side).

Limits of this evidence: the graded file contains only legs that some builder already chose, so it cannot say how unchosen board legs behave. The board snapshots end Nov 14 and carry no outcomes. `dabble_board.db`, the zstd parquet files and the gzipped audit panel were not opened.

---

## 2. What "survival" means on a 16-pick Hedge slip

16-pick Hedge table (per $1, `dabble_payouts.json`): 0 misses 10,000x; 1 → 250x; 2 → 20x; 3 → 8x; 4 → 3x; 5 → 1x; 6 → 0.5x; 7+ → 0.

Let M be the number of misses, s = (app all-hit total) / 10,000, and λ = 1 under H_prop (every tier scaled by s) or 0 under H_top (only the top tier scaled).

| Metric | Definition | Use |
|---|---|---|
| S6 | P(M ≤ 6) | Any return at all |
| S5 | P(M ≤ 5) | Table money-back; equals money-back survival only when s = 1 or under H_top |
| **MB** | P(payout ≥ stake) = P(M ≤ k\*), k\* = largest k with s^λ·t_k ≥ 1 | **Primary objective** |
| P0 | P(M = 0) | Top tier |
| EV | s·t_0·P(0) + s^λ·Σ t_k·P(k) | Entry gate (CLA-019 §6.4) |

Under H_prop, k\* steps down as shields deepen: k\* = 5 needs s ≥ 1; 4 needs s ≥ 1/3; 3 needs s ≥ 1/8; 2 needs s ≥ 1/20; 1 needs s ≥ 1/250.

### 2.1 Sixteen identical legs at the market price, independent [C]

Decimal d = 1/p (Dabble's overround is −0.002, [M]); total from CLA-019's fitted law.

| Leg p | Decimal | Fitted total | k\* | **MB, H_prop** | MB, H_top (= S5) | S6 | EV, H_prop | EV, H_top |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.513 | 1.95 | 10,000x | 5 | 12.5% | 12.5% | 26.0% | 0.70 | 0.70 |
| **0.533** | **1.875** | **10,000x** | **5** | **16.2%** | 16.2% | 31.6% | **1.10** | 1.10 |
| 0.550 | 1.82 | 5,781x | 4 | 8.5% | 19.8% | 36.6% | 0.92 | 1.29 |
| 0.563 | 1.78 | 3,814x | 4 | 10.3% | 22.8% | 40.7% | 0.81 | 1.48 |
| 0.580 | 1.72 | 2,245x | 3 | 4.7% | 27.2% | 46.1% | 0.69 | 1.81 |
| 0.600 | 1.67 | 1,228x | 2 | 1.8% | 32.9% | 52.7% | 0.59 | 2.34 |
| 0.632 | 1.58 | 487x | 1 | 0.7% | 43.0% | 63.2% | 0.48 | 3.62 |
| 0.667 | 1.50 | 186x | 1 | 1.4% | 54.8% | 73.8% | 0.39 | 5.95 |
| 0.700 | 1.43 | 79x | 1 | 2.6% | 66.0% | 82.5% | 0.34 | 9.50 |

Reading:

- Under H_prop, a shield raises the chance of landing in a paying tier and lowers what that tier pays by more. Money-back survival peaks at the shortest 1.0x price and collapses below about decimal 1.70.
- Under H_top the opposite slip is best on both survival and EV. CLA-019 argued a venue would not leave that open; the table shows how large the opening would be.
- The recent delivered slips averaged q = 0.632 [M]. Under H_prop that is a slip with about 0.7% money-back survival and EV near 0.48, however often it "nearly hit".
- MB has a cliff at each k\* threshold. A slip of 15 standard legs and one mild shield has s ≈ 0.96 and pays 0.96x at 5 misses. The optimizer therefore reports MB at two cut-offs, payout ≥ 1.0 and payout ≥ 0.9 of stake, and ranks on the second when the two disagree by more than 2 points.

### 2.2 Sensitivities [C]

| Change | Effect on S5 | Effect on table value G |
|---|---:|---:|
| +1 pt true probability on all 16 legs, near p = 0.56 | +2.5 pts | +24% |
| +1 pt on all 16, near p = 0.63 | +3.3 pts | +24% |
| One void (16 → 15-pick table), p = 0.533 | — | −4% |
| One void, p = 0.563 / 0.632 / 0.700 | — | −10% / −28% / −44% |

The void figures hold the scale s fixed; how the app re-prices a shielded slip after a void is not known.

---

## 3. Calibration

### 3.1 Measured on delivered slip legs [M]

Recent unique legs with a Dabble price (Nov 28–Dec 11, n = 293). "Model" is the raw manifest model probability.

| Cut | n | Hit | Market q | `p_est` | Model | Hit − q |
|---|---:|---:|---:|---:|---:|---:|
| All | 293 | 62.8% | 63.2% | 63.7% | 64.8% | −0.4 |
| NBA | 95 | 61.1% | 60.8% | 61.4% | 62.3% | +0.3 |
| NHL | 198 | 63.6% | 64.4% | 64.8% | 66.0% | −0.8 |
| NBA Less | 60 | 63.3% | 61.4% | 62.3% | 63.5% | +1.9 |
| NBA More | 35 | 57.1% | 59.8% | 60.0% | 60.3% | −2.7 |
| NHL Less | 134 | 63.4% | 66.3% | 67.3% | 70.0% | −2.9 |
| NHL More | 64 | 64.1% | 60.3% | 59.3% | 57.5% | +3.8 |

Binomial standard errors are 2.8 points for the full sample and 4–8 points for the cells; no cell differs from the market price.

By model-minus-market gap:

| Gap | n | Hit | Market q | Model |
|---|---:|---:|---:|---:|
| below −5 pts | 24 | 62.5% | 61.2% | 52.7% |
| −5 to 0 | 73 | 63.0% | 64.9% | 63.0% |
| 0 to +5 | 125 | 64.8% | 62.9% | 65.1% |
| +5 to +10 | 61 | 59.0% | 62.8% | 69.6% |
| +10 to +15 | 7 | 71.4% | 60.9% | 72.6% |
| ≥ +15 | 3 | 33.3% | 63.0% | 81.8% |

Hit rate tracks q in every row and does not rise with the gap. Where the model sat 5–10 points above the market, legs hit 10.6 points below the model.

By favourite-side decimal: below 1.45: 74.1% against q 75.0% (n = 54); 1.45–1.60: 63.4% against 65.7% (93); 1.60–1.75: 63.5% against 60.8% (85); 1.75–1.875: 41.7% against 55.7% (24); 1.875–2.10: 58.8% against 50.5% (34). The last two cells are small (z = −1.4 and +1.0) and pull in opposite directions. The standard band, which §2 says matters most, has only 34 graded legs. That is the main evidence gap and the reason for ticket T4.

October archive (model probabilities only, 243 unique legs): hit 61.3% against a stated 67.4%. NHL was 55.6% against 73.7% (n = 63).

### 3.2 Calibration adjustments in the optimizer

```
p_i = q_i − h_base − h_news,i                    q_i = (1/d_i) / (1/d_i + 1/o_i), same snapshot as the price
h_base = 0.005                                   reference-price error (CLA-019 §6.4)
h_news = 0.005  NHL skater leg, opposing goalie not yet confirmed            [P]; swap worth 0.5–1 pt (CLA-013)
       = 0.010  leg whose game starts more than 3 h after the entry lock      [P]
       = 0      otherwise
```

Model use is veto and tie-break only, as in CLA-019 Phase 0:

| Rule | Action |
|---|---|
| \|model − q\| ≥ 15 pts | Hard block (`GAP15_BLOCK`) |
| 10 ≤ \|gap\| < 15 | Excluded from slips (`GAP10_WATCH`) |
| 5 ≤ gap < 10 | Allowed; ranked after legs with \|gap\| < 5 at equal score. Not a haircut: the −3.8 pt shortfall has a standard error of 6.3 |
| League × side offsets | Shadow columns only. None of the four cells in 3.1 is distinguishable from zero, and CoS-038's larger panel has NHL Less at +1.5 pts (n = 1,974), opposite in sign to this sample |
| Any credit above q | Off until CLA-019 Test B passes |

No selection shrink is applied to q. Ranking by price is not ranking by model disagreement, and price-sorted cells track q in 3.1. This is re-checked prospectively (§8.3, endpoint E1).

---

## 4. Correlation

### 4.1 Measured in delivered slips [M]

Residual z_i = (hit_i − q_i)/√(q_i(1−q_i)) on the 293 recent unique legs; statistic = mean z_i·z_j over pairs on the same date (4,688 pairs). This is a phi-type correlation in hit orientation. For marginals near 0.6–0.65, latent Gaussian ρ ≈ phi / 0.62. "±" is 1/√pairs, which ignores that pairs share legs and games; true uncertainty is roughly 1.5–2 times larger.

| Pair type | Pairs | Residual corr. | Both hit (obs / exp) | Both miss (obs / exp) |
|---|---:|---:|---:|---:|
| Same team | 231 | +0.025 ± 0.066 | 93 / 82.8 | 32 / 38.2 |
| Opposing teams, same game | 250 | +0.024 ± 0.063 | 91 / 89.5 | 42 / 40.8 |
| Same player, two stats | 13 | +0.25 ± 0.28 | 6 / 4.3 | 2 / 2.3 |
| Different games, same league | 2,365 | −0.019 ± 0.021 | 942 / 906.6 | 314 / 355.4 |
| Different leagues | 1,829 | +0.030 ± 0.023 | 749 / 657.4 | 249 / 297.7 |

Same-game cells:

| Cell | Pairs | Residual corr. | Both miss (obs / exp) |
|---|---:|---:|---:|
| NHL same team, Less + Less | 46 | **+0.46 ± 0.15** | 14 / 5.8 |
| NHL opposing teams, Less + Less | 64 | +0.22 ± 0.13 | 16 / 9.4 |
| NHL same team, More + Less | 58 | **−0.29 ± 0.13** | 4 / 9.8 |
| NHL same team, More + More | 26 | +0.09 ± 0.20 | 4 / 4.3 |
| NBA same team, Less + Less | 47 | −0.15 ± 0.15 | 4 / 8.0 |
| NBA opposing teams, Less + Less | 23 | −0.34 ± 0.21 | 2 / 3.5 |
| NBA same team, More + Less | 41 | +0.11 ± 0.16 | 6 / 7.6 |

Aggregates: variance of summed residuals per game is 1.12 times the independent value (80 games with two or more legs); per date 1.20 (12 dates); per slip 1.02 (18 slips).

Interpretation. The signs match the physical story and CLA-002's cells: NHL scoring is shared (a high-scoring night beats every Less on that team and often the opponent's), NBA usage is rivalrous (one teammate's Under and another's Under compete). The NHL same-team Less+Less value is far above CLA-002's +0.105 latent for teammates on the same stat. With 46 pairs drawn from a few dozen games it is a reason to carry a wide band, not a new point estimate.

### 4.2 What dependence does to a 16-leg slip [C]

Game-factor Gaussian copula: leg i in game g hits iff √ρ_x·Z_0 + σ_i·√ρ_g·Z_g + √(1−ρ_x−ρ_g)·ε_i ≤ Φ⁻¹(p_i), with σ_i = ±1 for direction. All legs at the same p. G is table value at s = 1.

| Structure | p = 0.563: S5 | G | P0 | p = 0.632: S5 | G | p = 0.700: S5 | G |
|---|---:|---:|---:|---:|---:|---:|---:|
| 16 games × 1, independent | 22.8% | 2.11 | 0.010% | 43.0% | 9.8 | 66.0% | 42.5 |
| 8 × 2 same direction, ρ_g = 0.10 | 23.6% | 2.75 | 0.015% | 43.3% | 12.3 | 65.7% | 50.5 |
| 8 × 2 same direction, ρ_g = 0.25 | 24.7% | 4.12 | 0.026% | 43.7% | 17.3 | 65.2% | 65.8 |
| 8 × 2 **opposed**, ρ_g = 0.25 | 20.6% | 1.14 | 0.004% | 41.9% | 5.6 | 66.8% | 27.9 |
| 4 × 4 same direction, ρ_g = 0.25 | 27.6% | 12.1 | 0.095% | 45.0% | 41.3 | 64.1% | 126.8 |
| 4 × 4 same direction, ρ_g = 0.50 | 30.9% | 48.2 | 0.43% | 46.2% | 125.9 | 62.8% | 302.1 |
| 4 × 4, two-and-two opposed, ρ_g = 0.25 | 20.5% | 1.22 | 0.004% | 41.8% | 6.1 | 66.6% | 30.7 |
| 2 × 8 same direction, ρ_g = 0.25 | 31.7% | 48.7 | 0.43% | 46.7% | 123.6 | 62.8% | 290.8 |
| 16 × 1, slate factor ρ_x = 0.03 | 26.0% | 6.07 | 0.042% | 44.3% | 23.5 | 64.8% | 81.9 |
| 16 × 1, slate factor ρ_x = 0.06 | 28.4% | 13.9 | 0.110% | 45.4% | 45.4 | 64.1% | 134.3 |

Four consequences:

1. **Survival barely moves; the top tier moves a lot.** Under a 2-per-game cap and ρ_g ≤ 0.25, S5 changes by about 2 points at most (+1.8 same direction, −2.2 opposed, at p = 0.563). For same-direction pairs G rises by a factor of 1.3 to 2.0 and P0 by 1.5 to 2.5.
2. **The survival effect changes sign near p ≈ 0.65**, where expected misses (16·(1−p)) cross the 5-miss threshold.
3. **Opposed pairs lose in the unshielded regime on every metric.**
4. **Large positive G multipliers are not harvestable on trust.** `dabble_payouts.json` states that correlated same-game combinations change the multiplier in the bet slip. SLQ-071 measured realized same-game alignment at about zero on its panel [Q], and the copula amplifies any error in the marginals (FBQ-287 [Q]). A same-game stack is worth exactly what the app quotes for it; ticket T7 measures that.

### 4.3 Correlation bands used by the optimizer

Latent ρ in hit orientation. "Design" is the base case; the optimizer scores each candidate at the base and at both ends of the band, and ranks on the **worst** of the three (§6.2). That is the correlation penalty: a structure earns credit only if it helps across the whole band.

| Cell | Design ρ | Band | Basis |
|---|---:|---|---|
| NHL same team, same direction (points, assists, SOG) | +0.25 | [+0.05, +0.50] | CLA-002 +0.105 [Q]; this sample +0.46 phi [M] |
| NHL opposing teams, same direction | +0.10 | [0, +0.30] | +0.22 phi [M] |
| NHL same team, opposite directions | −0.20 | [−0.40, 0] | −0.29 phi [M] |
| NBA same team, same direction | −0.05 | [−0.20, +0.05] | CLA-002 −0.039 [Q]; −0.15 phi [M] |
| NBA opposing teams, same direction | 0 | [−0.20, +0.10] | CLA-002 ≈ 0 [Q]; −0.34 ± 0.21 [M] |
| NBA same team, opposite directions | 0 | [−0.10, +0.15] | +0.11 ± 0.16 [M] |
| NFL same game | +0.10 | [−0.10, +0.30] | CLA-002 game-total cell [Q]; NFL props are excluded upstream (CoS-028) |
| CBB, CFB same game | 0 | [−0.15, +0.15] | No estimate [P]; one leg per game |
| Different games, same league | 0 | [−0.02, +0.03] | −0.019 ± 0.021 [M] |
| Different leagues | 0 | [0, +0.03] | +0.030 ± 0.023 [M] |
| Same player, two stats | — | — | Not allowed (`one_stat_per_player`) |

Negative same-game cells are implemented by flipping σ_i for one leg of the pair. Blocks of three or more legs with mixed signs must pass a positive-semidefinite check; a block that fails is rejected, not repaired.

---

## 5. Board feasibility [M]

Seventeen public-feed snapshots, Nov 10–14. Every row is two-sided; mean overround −0.0020 to −0.0025, so q ≈ 1/d.

| | Minimum | Maximum |
|---|---:|---:|
| Two-sided rows per snapshot | 1,113 | 2,304 |
| Games on the board | 13 | 57 |
| NBA games / NHL games | 4 / 2 | 11 / 13 |
| Rows with favourite side at 1.875–1.95 | 205 | 378 |
| Distinct players in that band (games) | 101 (13) | 227 (51) |
| Rows at 1.75–1.875; distinct players | 254; 138 | 405; 300 |
| Share of rows where the Under is the favourite | 58% | 71% |

A slip of 16 standard-band legs with one leg per player and two per game needs 8 games and 16 players. The thinnest snapshot offers 13 games and 101 players before eligibility gates. The gates (injury, `app_not_offered`, gap, provenance) were not applied here, and these boards are six weeks old; T4 repeats the census on current boards after gates.

---

## 6. Optimizer specification

### 6.1 Inputs

Pool = board legs passing CLA-019 gates G0–G5, each with: `q`, `p` (§3.2), decimal `d`, `mu_hat` from the current payout law, league, event, team, player, stat, side, `start_utc`, news flags (injury status, goalie confirmation state and time), and model gap.

### 6.2 Objective

For a candidate set x of exactly 16 legs, compute the miss distribution P_x(k | ρ) with the block-factor copula of §4.2 (exact Poisson-binomial inside each quadrature node; no Monte Carlo needed at 16 legs) for ρ ∈ {band low, design, band high}.

```
MB(x)  = min over the three ρ settings of  P( payout ≥ 0.9 · stake )            # survival, pessimistic
EV(x)  = min over the three ρ settings of  s·t_0·P(0) + s^λ · Σ_{k=1..6} t_k·P(k)

maximize   MB(x)
subject to EV(x) ≥ EV_floor,  constraints C1–C10
tie-break  (MB within 0.5 pt): higher EV, then more games, then smaller Σ|gap|
```

`s` is the app-read total / 10,000 when quoted, otherwise Π mu_hat. `EV_floor` = 1.00 for entry (CLA-019 §6.4). Before a quote exists the optimizer ranks candidates and marks them `NOT_QUOTED`.

Two regimes are produced until T01 is read:

- **Regime P (H_prop, default).** Because any shield drops k\*, the search reduces to: 16 legs from the 1.875–1.95 band with the highest p, under the constraints. One mild shield (d ≥ 1.80, s ≥ 0.9) is allowed only as a substitute when the band cannot fill 16 slots.
- **Regime T (H_top, shadow).** Highest-p legs regardless of shield, p̄ typically above 0.65. Here same-direction NHL pairs reduce survival, so C4 tightens to one leg per team.

### 6.3 Constraints

| ID | Constraint | Type | Reason |
|---|---|---|---|
| C1 | Exactly 16 legs; one leg per player; at least 2 teams | Hard | Blaine's rule; Dabble rules |
| C2 | At most 2 legs per game (so at least 8 games). If fewer than 8 eligible games: cap 3. If fewer than 6: `NO_SLIP` | Hard | A postponement or blowout then touches at most 2–3 legs; §4.2 shows survival is insensitive at this cap |
| C3 | No opposed same-game pair in a cell whose band reaches below −0.10 (NHL same team More + Less; NBA teammates and opponents Less + Less only if the pessimistic score still ranks the slip first) | Hard for NHL, scored for NBA | §4.2 rows "opposed" |
| C4 | Same team: at most 2 legs (Regime P), 1 leg (Regime T) | Hard | Sign flip in §4.2 |
| C5 | Sport mix: no league above 10 of 16 when two leagues each have ≥ 6 eligible games; CBB + CFB combined ≤ 4 legs and 1 per game; NFL props excluded | Hard | League-level regime error; unestimated cells; CoS-028 |
| C6 | Side mix: at most 12 of 16 on one side | Hard | Shared scoring factor (NHL Less + Less across teams +0.22); date-level variance ratio 1.20 |
| C7 | Stat mix: at most 6 legs in one league × stat cell; at most 2 in a type on the z < −1.5 watch list | Hard | Existing G5; NHL SOG was 55.9% against q 58.2% on 68 legs [M] |
| C8 | Timing: lock 30–45 min before the earliest leg; all legs start within 5 h of lock; board age ≤ 30 min at lock | Hard | §7 |
| C9 | News: no player listed questionable, doubtful, game-time decision or in his first game back; no goalie-stat leg without a confirmed starter | Hard | Void cost (§2.2); broken-input marker (CLA-019 §3.2) |
| C10 | Bench: at least 6 ranked substitutes, each pre-checked against C1–C9 for the slot it would fill | Hard | A scratch before entry must never produce a 15-leg slip |

### 6.4 Algorithm

```
1. pool   <- gated legs with p, d, mu_hat, flags
2. seed   <- greedy fill by score_i = theta·ln(mu_hat_i) + kappa·p_i  (kappa = 1.37)
             Regime P: restrict to 1.875 <= d <= 1.95, theta = 1.   Regime T: theta = 0.
             skip a leg if adding it breaks C1–C9
3. if |seed| < 16: relax in order (cap 2 -> 3 per game; one mild shield); else NO_SLIP(reason)
4. improve: for each (in, out) swap that keeps C1–C9, recompute MB(x) and EV(x) exactly;
            accept the best improving swap; stop when none improves MB by >= 0.1 pt
5. bench  <- next 6+ legs by score that are feasible as single substitutes
6. emit   decision record (below); assert len(legs) == 16
7. quote  the slip in the app, read the all-hit total (and tier ladder if shown), recompute MB and EV,
          then ENTER / NO_SLIP by the EV floor
8. at lock: re-run G0 and C9; on failure substitute from bench, re-quote; bench exhausted -> NO_SLIP
```

The swap search is cheap: one exact evaluation is 3 band settings × at most 16 blocks × 41 nodes. A MILP is unnecessary at this size.

Decision record (extends CLA-019 §8.5): `slip_id`, `regime`, `n_legs` (must equal 16), `legs[]` with `q, p, d, mu_hat, h_news, gap_pp, event_id, team, side, stat, start_utc, news_state`, `blocks[]` with cell and ρ band, `miss_pmf` at the three ρ settings, `MB_1.0`, `MB_0.9`, `S5`, `S6`, `P0`, `EV` for λ ∈ {1, 0}, `constraints_relaxed[]`, `bench[]`, `quote_id`, `app_all_hit_x`, `decision`, `reason`.

Golden values for unit tests: every row of the tables in §2.1 and §4.2.

---

## 7. News timing: injuries and NHL goalies

| Fact | Source |
|---|---|
| NHL starter confirmations were mostly observed 400–500 min before puck drop; two late flips came near T−57 and T−70 min | CLA-013 [Q] |
| A starter-to-backup swap is worth about 0.1 goals, or 0.5–1 pt on a skater points leg | CLA-013 [Q] |
| The served NHL model has no opposing-goalie input | CLA-013 [Q] |
| A void reduces the leg count and re-tiers the slip | `dabble_payouts.json` [Q] |
| One void costs 4% / 10% / 28% / 44% of table value at p = 0.533 / 0.563 / 0.632 / 0.700 | §2.2 [C] |

Protocol:

| Time before earliest leg | Action |
|---|---|
| T−180 min | Fetch board; build pool; first candidate slips for both regimes; quote them |
| T−90 min | Refresh injuries and lineups; record each NHL game's goalie state (`confirmed`, `expected`, `unknown`) with first-seen time |
| T−45 to T−30 min | Lock window. Board ≤ 30 min old. Re-run C9. Substitute from bench if needed and re-quote. Enter or log `NO_SLIP` |
| After lock | No edits. Late scratches are recorded with their time for the void-rate study (T6) |

Rules that follow from the numbers:

- **Goalie news does not gate skater legs.** The expected cost of an unconfirmed starter is the swap probability times at most 1 point. The 0.5-point haircut in §3.2 is already conservative. Goalie-stat legs (saves, goals against) are excluded until confirmed and re-priced.
- **Void risk gates harder than goalie risk.** Excluding questionable and returning players (C9) is the main protection of the 16-leg count. NBA late-scratch timing has no measurement in this repo [P]; T6 collects it.
- **Do not chase late games.** A leg starting 4 hours after lock carries 4 hours of news the slip cannot react to. C8 bounds it and `h_news` prices it.

---

## 8. Validation

### 8.1 Slip-level survival on past slips [M]

Slips with 16 graded legs; prediction is the exact independent Poisson-binomial from each slip's own leg probabilities.

| Set | Slips (dates) | Mean hits obs / exp | ≤3 misses obs / exp | ≤5 misses obs / exp | ≤6 misses obs / exp | Variance ratio |
|---|---:|---:|---:|---:|---:|---:|
| Recent, `p_est` | 18 (11) | 10.22 / 10.16 | 3 / 2.64 | 9 / 8.15 | 12 / 11.28 | 1.02 |
| Recent, market q | 16 (11) | 10.25 / 10.05 | 3 / 2.15 | 8 / 6.90 | 11 / 9.71 | 1.06 |
| Archive (Oct 21–Nov 2), model p | 14 (6) | 9.64 / 10.39 | 3 / 2.65 | 4 / 6.54 | 7 / 8.90 | 1.54 |

Observed miss counts, recent 18: three slips at 3 misses, four at 4, two at 5, three at 6, one at 7, two at 8, two at 9, one at 10. No slip had fewer than 3 misses; 1.07 were expected.

The recent slips' survival was predictable from market-level probabilities and independence. The archive's shortfall is a marginal error (model probabilities 6 points too high), which is what inflates its variance ratio. Slips on the same date share legs, so these 18 are not 18 independent trials.

Slips with four or more legs in one game (6 of the 16 priced slips) averaged 6.33 misses against 6.68 expected: no visible concentration penalty in this sample.

### 8.2 Pilot re-selection on dates with a choice [M]

Four recent dates had at least 30 unique graded, priced legs (Dec 7, 8, 10, 11; pools of 32, 64, 31, 40). Each rule picks 16 with one leg per player; "cap" is 2 per game or the smallest feasible cap (3 on Dec 7, 4 on Dec 11, because those pools span only 7 and 5 games). Paid values use the fitted total and H_prop.

| Rule | Misses by date | Hits / 64 | Mean q | Predicted S5 (sum over 4) | Slips ≤5 misses | Mean fitted total | Mean EV (H_prop) | Paid per $1 (H_prop) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Highest q, capped | 4, 6, 6, 5 | 43 (67.2%) | 0.644 | 1.82 | 2 | 461x | 0.42 | 0.06 |
| Highest q, no cap | 3, 6, 6, 6 | 43 (67.2%) | 0.646 | 1.84 | 1 | 443x | 0.42 | 0.09 |
| Value index, capped | 7, 4, 5, 9 | 39 (60.9%) | 0.578 | 1.07 | 2 | 3,789x | 0.60 | 0.56 |
| Value index, no cap | 7, 6, 4, 10 | 37 (57.8%) | 0.574 | 1.04 | 1 | 4,507x | 0.61 | 0.15 |

What this does and does not show:

- Realized hit rates sit within one standard error (6 points) of the market price for every rule. The pilot does not separate the rules.
- The high-q rule "survived" in the table sense as often as predicted and was paid almost nothing, which is §2.1 in miniature. The value-index result is one 4-miss slip at a fitted 7,372x; it is an anecdote.
- The per-game cap cost nothing measurable in hit rate.
- A true Regime P test was impossible: only Dec 8 had enough standard-band legs in the pool (the C and D slips), and on Dec 10 every graded leg was below decimal 1.60.
- The pools contain only legs a builder had already chosen, and every date is exposed.

### 8.3 Prospective validation (pre-registered, paper only)

Protocol as CLA-019 §7.1 (first pregame row, parameters frozen and hashed before the first date, event-clustered bootstrap, grading two days after). Start date: the first slate after the PREREG commit.

| ID | Endpoint | Population | Pass | Sample |
|---|---|---|---|---|
| E1 | Calibration of p on optimizer-selected legs, Regime P | 16 legs per slate | mean(win − p) within ±4.5 pts and one-sided 95% lower bound above −5 pts | 600 legs (about 38 slates); SE 2.2 pts at design effect 1.2 |
| E2 | Standard-band calibration on the whole board | All gated legs at 1.875–1.95 | mean(win − q) within ±2 pts, by league | ≥ 3,000 legs per league (about two weeks) |
| E3 | Pair cells | All gated same-game pairs on the board | Each cell's estimate inside its §4.3 band; band then narrowed to estimate ± 2 SE | ≥ 6,400 pairs per cell (design effect 4 gives ±0.05) |
| E4 | Survival forecast | Daily slips, both regimes | Brier score of predicted MB and S6 no worse than the independent forecast; reliability table | Monitoring only |
| E5 | Void and scratch rate by lock lead time | Every selected and bench leg | Reported; sets `h_news` and the C8 window | 600 legs |
| E6 | Same-game quote adjustment | Probe quotes, no entry | App total for a slip with one same-team pair against the same slip with that leg swapped | 10 probe pairs |

Slip outcomes cannot certify the optimizer. Separating a 16.2% survival rate from 12.5% at 80% power takes about 1,400 slips per arm. Certification therefore rests on E1–E3 (legs and pairs, hundreds to thousands per day) plus unit tests of the arithmetic against §2.1 and §4.2.

A historical replay is available to a runner with Python: CoS-038's panel of 24,721 deduplicated graded Dabble legs would support E2 and E3 immediately on exposed data, and a day-by-day optimizer replay of roughly 40 slates. It was not readable in this session.

---

## 9. Tickets

| ID | Pri | Owner | Work | Done when |
|---|---|---|---|---|
| T1 | P0 | Blaine + Dabble Picks (10 min) | CLA-019 T01: read the settled payout of any entry with 1–6 misses and s < 1 | H_prop or H_top recorded with evidence; the optimizer's default regime is set |
| T2 | P0 | Blaine + Dabble Picks | CLA-019 T02 probe quotes, plus E6 same-game probe pairs | Payout law refit; same-game adjustment factor recorded |
| T3 | P1 | OpenCode | Joint library: block-factor copula miss pmf, MB at two cut-offs, EV for λ ∈ {0, 1}, 15- and 14-pick tables for void scenarios | Reproduces §2.1 and §4.2 to three figures; property test: independent case equals Poisson-binomial to 1e-9 |
| T4 | P1 | Freebuff | Current-board census after gates: eligible standard-band legs, players and games per slate for the last 14 days | States on how many slates Regime P fills 16 legs under C1–C9 |
| T5 | P1 | Freebuff | Replay E2 and E3 on the CoS-038 panel (exposed); publish cell estimates with game-clustered intervals | §4.3 bands confirmed or replaced |
| T6 | P1 | OpenCode | Timing sidecar: first-seen goalie confirmation, injury status changes and scratch times per board leg | Void rate by lock lead time after 600 legs |
| T7 | P1 | OpenCode | Paper optimizer (§6.4) emitting both regimes, bench and decision record; hard assertion `n_legs == 16` | Runs on a saved board; never emits another size; `NO_SLIP` reasons logged |
| T8 | P2 | Freebuff | PREREG and prospective scoring of E1–E5 | Verdicts with clustered intervals |
| T9 | P2 | Dabble Picks | Retire non-16 artifacts from the builder path (`delivered6`, `delivered8`, `delivered12` variants exist in `slips/` from November) | Builder has no code path that writes a slip of another size |

Order: T1 and T2 first, since they choose the regime and the payout law. T3, T4 and T5 in parallel. T7 after T3. T8 runs about five weeks.

---

## 10. What is not established

- Whether partial tiers scale (T1). Every money-back number under "H_prop" depends on it.
- The payout law between decimals 1.67 and 2.50 and for mixed slips (CLA-019 §5.2). §2.1 inherits that fit.
- How Dabble adjusts the total for same-game legs (T2/E6).
- Standard-band leg calibration: 34 graded legs here, hitting 58.8% against 50.5%, which is noise.
- The §4.3 bands for NHL same-direction pairs are wide because two sources disagree (+0.105 latent in CLA-002, +0.46 phi here on 46 pairs).
- `h_news` values and the 5-hour window are priors.
- Standard errors in §3 and §4 are not clustered; no bootstrap could be run in `jq`.

## Appendix A. Reproduction

All computations are single inline `jq` programs.

- Extract: `jq -R -s` over `research/freebuff_runs/dabble_hedge_legs.csv`, keeping `result ∈ {win, loss}`, written to `reports/CLA-055_scripts/legs_graded.jsonl`.
- §3.1, §4.1: `jq -s` over the extract; unique legs by `key`; residuals against `q`; all same-date pairs.
- §8.1: per-slip Poisson-binomial by the recursion `new[k] = old[k]·p + old[k−1]·(1−p)`.
- §2.1, §4.2: Φ by Abramowitz–Stegun 26.2.17 (error below 1e-7), Φ⁻¹ by 50-step bisection, factor grid of 41 nodes on [−6, 6] with normalized Gaussian weights, block pmfs convolved across games.
- §5: `cat data/dabble_board/board_*.json | jq -c`, favourite price = min(over, under).
- §8.2: greedy pick by score with per-player and per-game counters; μ(d) from CLA-019.

`reports/CLA-055_scripts/README.md` lists the files.

## Appendix B. Files written

- `research/claude_architect/reports/cla-055_dabble_16_leg_survival___correlation_optimizer.md` (this report)
- `research/claude_architect/reports/CLA-055_scripts/legs_graded.jsonl` (704-leg extract)
- `research/claude_architect/reports/CLA-055_scripts/README.md`
