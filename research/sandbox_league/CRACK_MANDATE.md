# Sandbox League Retarget: The Market-Cracking Mandate

**Effective:** December 31, 2026 (Blaine Tanner directive, 12:14 AM PT)  
**Supersedes:** Generic paper-trading fitness and all median/hit-rate objectives in `research/sandbox_league/` and `arenas/`.

## 1. Single Objective & Fitness Law

Every pod, agent, and arena in the Pro Bettor Sandbox League now optimizes **one and only one objective**:

> **Beat the market price after fees on strictly pregame data (`game_date < 2026-12-28`), scored by `research/crack/harness.py`.**

### Retired Fitness Measures (Permanently Banned)
- **Hit rate inside a price band** (e.g., 90% in the 0.88–0.92 band is just the band's implied probability, not edge).
- **Player trailing median (`y_over_med`)** or naive 50% base-rate lift (caused the Dec 30 `energy_psych` review FAIL).
- **Synthetic-only ROI** (synthetic arenas such as `arena_book_vs_sharp.py` may generate hypotheses, never count as edge).
- **Unclustered or uncorrected p-values** (all finalists must pass game-clustered bootstrap 95% CI > 0 and BH-FDR `q <= 0.05` across the full finalist family).

## 2. Six Competing Creative Crack Pods

Each pod runs **1,500 vectorized strategy agents × 8 generations** per sport-market (**12,000 variants per evolution; 432,000 variants across NBA, NCAAB, NFL Spread & Total**), spawning, culling the bottom 50% each generation, and crossbreeding the top 20% elite parents on **Agent37 prepaid compute**:

| Pod ID | Team Name | Creative Focus & Feature Lens | Mutation / Search Style |
|---|---|---|---|
| `oddsmaker_vs_sharp` | Oddsmaker-vs-Sharp Arena | Cross-book dispersion (`spread_std`, `total_std`), steam moves (`spread_move`, `total_move`), sharp-soft gaps, vig overround | Adversarial contrarian + steam-timing linear/interaction weights |
| `news_lag_hunters` | News-Lag & Fatigue Hunters | Rest differentials (`rest_diff`), B2B (`b2b_diff`), road fatigue, schedule density, injury/lineup/goalie proxies | Asymmetric threshold & regime-conditional weights |
| `ladder_consistency` | Ladder-Consistency & Key-Number Hunters | Market implied prob (`p_mkt_*`), key-number hooks, extreme spread/total tails, alt-hit skew | Tail-focused nonlinear gating + threshold optimization |
| `rfq_correlation` | RFQ-Correlation & Co-Movement Hunters | Joint spread × total interactions, blowout-vs-total skew, pace × margin coupling | Pairwise product interactions (`x_i * x_j`) between spread & total features |
| `bias_miners` | Behavioral Bias Miners | Favorite-longshot, home/road public bias, favorite-over / dog-under public shading, closing-price calibration | Price-band-conditioned residual weights |
| `wild_ideas` | Wild-Ideas Moonshot Pod | Unconstrained full-feature pool + random pairwise nonlinear interactions (weather, tempo, circadian, form, streaks) | High-exploration 3× mutation rate + aggressive crossover |

## 3. Evolution, Culling & Crossbreeding Protocol

- **Chronological Split (strictly pre-holdout, `game_date <= 2026-12-26`):**
  - Earliest 60% of distinct dates: **Train** (agent evolution, culling, crossover, mutation).
  - Next 20% of distinct dates: **Validation** (select top 2 frozen finalists per pod-market).
  - Latest 20% of distinct dates: **Frozen OOS Test** (scored ONCE via `research/crack/harness.py`).
- **Training Fitness:** Shrunk fee/vig-adjusted net edge per bet `sum(y - cost) / (n_bets + 60)` with a minimum volume floor (`n_bets >= 40`) so agents cannot game fitness with 3 lucky bets.
- **Culling:** Bottom 50% (750 agents) culled every generation; top 50% survive (elitism).
- **Crossbreeding:** Top 20% (300 elite agents) breed the 750 replacements via uniform weight crossover + Gaussian mutation + threshold jitter.

## 4. Promotion to `research/crack/HYPOTHESES.md`

1. Every frozen finalist is evaluated once on the OOS test split via `research/crack/harness.py` (game-clustered 95% CI, `delta_logloss`, vig/fee-adjusted ROI, BH-FDR `q` across the entire finalist family).
2. Survivors with `status == "CANDIDATE_EDGE"` (`edge > 0`, 95% CI lower bound > 0, BH `q <= 0.05`, `n >= 100`) are logged to `research/crack/HYPOTHESES.md` under **Sandbox Survivors** and queued for independent manager review (`research/review/ANALYSIS_REVIEW_CHECKLIST.md`).
3. Nothing counts as `CRACKED` until it passes `harness.py` + BH-FDR + manager review.

## 5. Relaunch Commands (Prepaid Compute Only — Agent37, Never Runpod)

```bash
cd /workspace/master-betting
bash research/sandbox_league/relaunch_crack_agent37.sh
# Or directly:
python3 research/sandbox_league/relaunch_crack_league.py --compute agent37 --seed 20261231 --max-cost 1.0
# Local scaled fallback:
nice -n 19 python3 research/sandbox_league/relaunch_crack_league.py --compute local --seed 20261231 --pop 500 --gens 5
```
