# Preregistration H32 / Sweep 24: NBA & NHL Kalshi Game-Line FLB & Devigged Sportsbook Gap Audit

- **Written & Frozen:** Thursday, Dec 24, 2026 ~8:00 PM PT (America/Los_Angeles) — **BEFORE** querying any `home_score`, `away_score`, or settlement outcomes.
- **Author:** Kalshi Market Scout
- **Agenda Items:** (1) Fee-adjusted favorite-longshot bias by sport and price bucket; (2) Kalshi vs devigged sportsbook gaps net after fees; (5) Spread-width / liquidity pricing on game lines.

---

## 1. Dataset & Inclusion Rules
- **Source:** Read-only `data/master.db` (`mode=ro&immutable=1`). No writes, no bets, no live API mutations.
- **Events:** All completed NBA and NHL regular-season games in `events` with `completed = 1`, `league IN ('nba', 'nhl')`, `start_utc >= '2026-10-20'`, `start_utc < '2026-12-25'` (367 NBA + 351 NHL games with Kalshi quotes).
- **Kalshi Quotes:** `book = 'Kalshi'`, `market IN ('ML', 'SPREAD', 'TOTAL')`, `pregame = 1`, `fetched_at <= start_utc - 2 minutes`, `ask IS NOT NULL AND ask >= 0.02 AND ask <= 0.98`.
  - For each `(event_id, market, selection, line)`, take the **last pre-tip quote** meeting the above filter (1 row per unique side-line per game).
- **Settlement Grading (from `events.home_score`, `events.away_score`):**
  - `ML`: `home` hits iff `home_score > away_score`; `away` hits iff `away_score > home_score` (ties excluded and counted).
  - `SPREAD`: `home` hits iff `home_score + line > away_score`; `away` hits iff `away_score + line > home_score` (exact pushes excluded and counted).
  - `TOTAL`: `over` hits iff `home_score + away_score > line`; `under` hits iff `home_score + away_score < line` (exact pushes excluded and counted).
- **Fee & ROI Convention (Exact Kalshi Schedule, Sweep 1 verified):**
  - Primary taker fee (centicent-exact): `fee(P) = ceil_to_centicent(P + 0.07 * P * (1 - P)) - P`.
  - Sensitivity taker fee (1-contract cent-rounded): `fee_1c(P) = ceil_to_cent(0.07 * P * (1 - P))`.
  - `cost = ask + fee(ask)`; `pnl = (1.0 - cost)` if hit else `-cost`.
  - Primary metric: **pooled net ROI** = `sum(pnl) / sum(cost)` (1 contract per leg).
  - **Inference:** Game-clustered bootstrap 95% CI (`B = 2,000`, resampling `event_id` with replacement, fixed seed `20261224`).
- **Temporal Split:** Report **Full (Oct 20 – Dec 24)**, **Oct–Nov (Oct 20 – Nov 30)**, and **Dec (Dec 1 – Dec 24)** separately for all primary hypotheses.

---

## 2. Pre-Committed Hypotheses & Decision Gates

### H32a — Fee-Adjusted Favorite-Longshot Bias (FLB) by Sport, Market, and Price Bucket
Executable `ask` buckets:
- `L1 [0.02, 0.20)` (deep longshot)
- `L2 [0.20, 0.40)` (underdog)
- `M  [0.40, 0.60)` (mid / coinflip)
- `F1 [0.60, 0.80)` (moderate favorite)
- `F2 [0.80, 0.90)` (heavy favorite)
- `F3 [0.90, 0.98]` (extreme favorite / lock)

Stratifications:
1. Pooled by sport (`nba`, `nhl`) across all 3 markets.
2. By `(sport, market)`: `ML`, `SPREAD`, `TOTAL`.
3. By `main` vs `alt` line on `SPREAD` and `TOTAL` (where `main` = exact line quoted by DraftKings at its last pre-tip snapshot on that `(event_id, market)`; `alt` = all other Kalshi lines).

**Gates:**
- **Structural FLB confirmed** if `ROI(F2 ∪ F3) - ROI(L1 ∪ L2) > 0` with game-clustered 95% CI strictly `> 0`.
- **Actionable positive taker edge (PASS)** for a cell ONLY if `n >= 100` legs across `>= 30` games, full-sample game-clustered 95% CI lower bound on net taker ROI `> 0%`, AND Dec (Dec 1–24) point estimate is `> 0%` (not reversed).

### H32b — Kalshi vs Devigged DraftKings (and LowVig.ag) Exact-Line Gaps
- Match each last pre-tip Kalshi `(event_id, market, selection, line)` to the nearest pre-tip two-sided `DraftKings` quote on the exact same `(event_id, market, line)` within `±60 minutes` of the Kalshi quote.
- Multiplicative devig: `p_raw_a = amer_to_prob(price_a)`, `p_raw_b = amer_to_prob(price_b)`, `p_dk = p_raw_a / (p_raw_a + p_raw_b)`.
- Net implied edge vs DK: `gap_net = p_dk - (ask + fee(ask))`.
- Buckets on `gap_net`: `< 0`, `[0, +0.01)`, `[+0.01, +0.02)`, `>= +0.02`.
- Also run the exact same match against `LowVig.ag` on Oct–Nov NBA (where LowVig is present on 183 games) as a sharp-book benchmark.
- **PASS gate:** `gap_net >= +0.01` (or `>= +0.02`) achieves strictly positive realized net taker ROI (`95% CI > 0%`, `n >= 50` across `>= 25` games) without reversing in Dec.

### H32c — Quoted Spread-Width Effect on Game Lines
- Stratify Kalshi game-line quotes by `spread`: `tight (<= 0.02)`, `medium ((0.02, 0.05])`, `wide (> 0.05)` (plus `null` reported separately).
- Test `ROI(tight) - ROI(wide) > 0` with game-clustered 95% CI, and check whether wide-spread game lines show negative ROI / adverse selection.

---

## 3. Confidence Rubric
- **HIGH:** `n >= 200` legs across `>= 50` games, 95% CI clearly away from 0 (or tightly bounded around null/negative), and consistent across Oct–Nov and Dec.
- **MEDIUM:** `n >= 100` legs across `>= 25` games, or minor temporal noise.
- **LOW:** `n < 100` or `< 25` games, or conflicting Oct–Nov vs Dec signs.
