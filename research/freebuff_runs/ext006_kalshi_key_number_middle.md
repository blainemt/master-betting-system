# EXT-006: Kalshi Binary-Market Key-Number Middles & Corridor Arbitrage (NFL/NHL/NBA)

**Verdict: REJECTED**

Research only. Read-only data. All new files in `research/freebuff_runs/` only. No bets placed.

## Bottom line

Buying Favorite ML YES + Underdog +3.5 YES (NFL/NBA) or Dog +1.5 YES (NHL) is a never-$0 pair that pays $1 normally and $2 when the favorite wins inside the corridor (1-3 points; 1 goal in NHL). At a fair no-vig market the pair costs exactly 1 + P(corridor). In every real-price sample the tradable ask cost plus Kalshi taker fees exceeds 1 + realized (or walk-forward expected) corridor probability. The key number 3 is real in NFL outcomes, but the market already charges for it; no walk-forward post-fee positive-EV subset survives. Verdict: **REJECTED** (no DEPLOYABLE_FIX, no EDGE).

## Data & coverage

- NFL: 1079 completed games 2023-24..2026-27 YTD (2023-09-07 to 2026-12-21); F3=224 games across 49 dates.
- NBA: 4121 games 2023-24..2026-27 YTD (2023-10-24 to 2026-12-23); F3=429 games across 59 dates. 2026-27 closing prices from real DraftKings lines in `data/game_lines.db` (read-only).
- NHL: 4504 games 2023-24..2026-27 YTD (2023-10-10 to 2026-12-22); F3=587 DK games + 435 real Kalshi quote games (2026-10-23 to 2026-12-22, 15+ dates).
- Real Kalshi spread ladders: 15 NBA games with -3.5 pair quote and 12 with exact-3 (-2.5/-3.5) quote on 2026-12-23; NFL HOU@PHI 2026-12-24 future quote.

## 1. Empirical corridor hit rates (exact)

### NFL (Fav wins by 1-3)

| Abs closing spread | n | P(Fav by 1-3) | P(exact 3) |
|---|---:|---:|---:|
| 0-1.5 | 109 | 17.43% | 13.76% |
| 2-2.5 | 151 | 13.25% | 6.62% |
| 3-3.5 | 286 | 15.38% | 10.84% |
| 4-4.5 | 88 | 10.23% | 5.68% |
| 5-6.5 | 170 | 14.12% | 7.06% |
| 7+ | 275 | 7.27% | 3.64% |

### NBA (Fav wins by 1-3)

| Abs closing spread | n | P(Fav by 1-3) | P(exact 3) |
|---|---:|---:|---:|
| 0-1.5 | 448 | 7.81% | 3.12% |
| 2-2.5 | 402 | 9.95% | 3.73% |
| 3-3.5 | 416 | 10.58% | 2.88% |
| 4-4.5 | 401 | 9.48% | 3.74% |
| 5-6.5 | 691 | 8.83% | 3.47% |
| 7+ | 1763 | 5.79% | 2.50% |

### NHL (Fav wins by 1 goal / 1-2 goals)

| Fav ML prob bin | n | P(Fav by 1) | P(Fav by 1-2) | P(exact 3) | mean cost (real odds+fee) |
|---|---:|---:|---:|---:|---:|
| 0.5-0.55 | 1322 | 21.33% | 33.21% | 12.25% | 1.2957 |
| 0.55-0.6 | 1413 | 22.86% | 32.91% | 13.38% | 1.3010 |
| 0.6-0.65 | 884 | 21.38% | 33.82% | 14.25% | 1.2987 |
| 0.65-0.7 | 506 | 23.52% | 34.58% | 19.17% | 1.2938 |
| 0.7-0.8 | 362 | 21.82% | 38.67% | 19.61% | 1.2828 |
| 0.8+ | 17 | 17.65% | 29.41% | 29.41% | 1.2323 |

NHL pooled: P(Fav by 1)=22.09%, P(Fav by 1-2)=33.81%, P(exact 2)=11.72% (empty-net proxy), P(exact 3)=14.43%, OT rate=22.09%.

Total-tercile check (corridor 1-3 rate by spread bin and total tercile: 0=Low, 1=Mid, 2=High):

| Sport | spread bin | total tercile | n | P(corr 1-3) | P(exact 3) |
|---|---|---:|---:|---:|---:|
| NFL | 2-2.5 | 0 | 52 | 11.54% | 3.85% |
| NFL | 2-2.5 | 1 | 52 | 11.54% | 3.85% |
| NFL | 2-2.5 | 2 | 47 | 17.02% | 12.77% |
| NFL | 3-3.5 | 0 | 97 | 17.53% | 12.37% |
| NFL | 3-3.5 | 1 | 87 | 14.94% | 10.34% |
| NFL | 3-3.5 | 2 | 102 | 13.73% | 9.80% |
| NFL | 4-4.5 | 0 | 26 | 11.54% | 3.85% |
| NFL | 4-4.5 | 1 | 33 | 12.12% | 6.06% |
| NFL | 4-4.5 | 2 | 29 | 6.90% | 6.90% |
| NBA | 2-2.5 | 0 | 121 | 8.26% | 1.65% |
| NBA | 2-2.5 | 1 | 123 | 10.57% | 4.07% |
| NBA | 2-2.5 | 2 | 158 | 10.76% | 5.06% |
| NBA | 3-3.5 | 0 | 139 | 11.51% | 5.04% |
| NBA | 3-3.5 | 1 | 135 | 9.63% | 1.48% |
| NBA | 3-3.5 | 2 | 142 | 10.56% | 2.11% |
| NBA | 4-4.5 | 0 | 136 | 8.82% | 2.94% |
| NBA | 4-4.5 | 1 | 129 | 11.63% | 4.65% |
| NBA | 4-4.5 | 2 | 136 | 8.09% | 3.68% |

## 2. Real market test: pair cost vs FairValue = 1 + P(corridor)

Kalshi taker fee per leg uses exact schedule `ceil(0.07*C*P*(1-P)*100)/100` at C=1.

| Sample (real prices) | n | Mean cost | Mean payoff | Mean profit/pair | ROI | ROI 95% CI | Max DD ($1) |
|---|---:|---:|---:|---:|---:|---|---:|
| NFL |spread|=3.5, closing ML+spread odds + taker fee | 125 | 1.2198 | 1.144 | -0.0758 | -6.21% | [-0.1083, -0.0039] | 9.4702 |
| NBA 2026-27 |spread|=3.5, DK ML+spread + taker fee | 44 | 1.18 | 1.0909 | -0.0891 | -7.55% | [-0.1341, 0.0016] | 4.1932 |
| NHL 2023-27, real closing ML+puckline + taker fee | 4504 | 1.2965 | 1.2209 | -0.0755 | -5.83% | [-0.0681, -0.0486] | 340.2456 |
| NHL 2026-27, REAL KALSHI fav ML ask + Dog +1.5 ask | 435 | 1.2692 | 1.2345 | -0.0347 | -2.74% | [-0.0573, 0.0032] | 15.74 |
| NBA 2026-12-23, REAL KALSHI ladders (Fav ML ask + -3.5 NO ask) | 15 | 1.1354 | 1.0667 | -0.0687 | -6.05% | [-0.1257, 0.0638] | 1.4906 |

Real Kalshi NHL: cost - 1 mean = 0.2692 vs realized corridor 23.45% and market-implied (Kalshi devig) corridor 21.71%. Fraction where cost-1 < implied fair corridor: 0.00%; fraction where cost-1 < walk-forward P_hat: 0.92%. Zero-fee (maker-rate) mean profit would be 0.0053 (0.43% ROI) before adverse selection, but no `shadow_quotes.db` exists to certify maker fills, so no maker claim is made.

NBA 2026-12-23 real Kalshi ladders: mean pair cost=1.1354, cost-1=0.1354, walk-forward train P_hat(corridor)=0.0807, realized corridor hit=6.67%. NFL HOU@PHI future quote: pair cost=1.1802 (cost-1=0.1802) vs train P_hat(corridor)=0.0927.

## 3. -2.5 vs -3.5 key-number-3 relative-value test

### Is exact margin 3 elevated vs a smooth normal margin distribution?

| Sport | spread bin | n | empirical P(exact 3) | normal baseline | excess (pp) |
|---|---|---:|---:|---:|---:|
| NFL | 2-2.5 | 151 | 6.62% | 3.14% | 3.48 |
| NFL | 3-3.5 | 286 | 10.84% | 3.13% | 7.71 |
| NFL | 4-4.5 | 88 | 5.68% | 3.10% | 2.58 |
| NBA | 2-2.5 | 402 | 3.73% | 2.91% | 0.82 |
| NBA | 3-3.5 | 416 | 2.88% | 2.91% | -0.03 |
| NBA | 4-4.5 | 401 | 3.74% | 2.90% | 0.84 |

NFL has a real key-number-3 spike near spreads 3-3.5 (+7 to +8 pp vs smooth normal); NBA has almost no exact-3 spike. The market prices this spike: on real Kalshi NBA ladders (n=12 games with both -2.5 and -3.5 strikes), implied exact-3 from mids = 3.38%, walk-forward train P_hat = 3.28%, realized = 0.00%; tradable cost-1 = 0.0842 (includes crossing the ladder + 2 taker fees), giving mean profit -0.0842 per pair (ROI -7.76%). NFL HOU@PHI ladder implies exact-3 mid=0.09 while its tradable exact-3 cost-1=0.14 vs train P_hat=0.0502 -> negative EV.

## 4. Walk-forward ROI, hit rate, max drawdown, liquidity

| Sport / sample | Fold | n test | Realized corridor | Pred (train bucket) | All-games ROI (post-fee) | Rule trades | Rule profit |
|---|---|---:|---:|---:|---:|---:|---:|
| NFL calibration | 2023 -> 2024 | 285 | 14.04% | 14.22% | n/a | None | None |
| NFL calibration | 2023-2024 -> 2025 | 285 | 12.28% | 14.23% | n/a | None | None |
| NFL calibration | 2023-2024-2025 -> 2026 | 224 | 9.82% | 13.30% | n/a | None | None |
| NBA calibration | 2023-24 -> 2024-25 | 1230 | 7.97% | 8.14% | n/a | None | None |
| NBA calibration | 2023-24-2024-25 -> 2025-26 | 1231 | 7.80% | 7.68% | n/a | None | None |
| NBA calibration | 2023-24-2024-25-2025-26 -> 2026-27 | 429 | 6.76% | 8.14% | n/a | None | None |
| NHL real close prices | 2023-24 -> 2024-25 | 1294 | 21.33% | 22.12% | -7.44% | 0 | 0.0 |
| NHL real close prices | 2023-24-2024-25 -> 2025-26 | 1312 | 22.48% | 21.26% | -6.26% | 1 | 0.13 |
| NHL real close prices | 2023-24-2024-25-2025-26 -> 2026-27 | 587 | 23.00% | 21.96% | -5.66% | 0 | 0.0 |
| NFL 3.5 real price | 2023 -> 2024 | 25 | 32.00% | 23.32% | 8.81% | 17 | 0.4 |
| NFL 3.5 real price | 2023-2024 -> 2025 | 39 | 10.26% | 20.30% | -9.90% | 16 | -2.56 |
| NFL 3.5 real price | 2023-2024-2025 -> 2026 | 30 | 6.67% | 18.06% | -12.77% | 0 | 0.0 |
| NBA 3.5 real price | 2023-24..2025-26 -> 2026-27 (exact 3.5 subset) | 44 | 9.09% | 10.85% | -7.55% | 0 | 0.0 |
| NHL Kalshi 2026 F3 | 2023-24..2025-26 -> 2026-27 | 435 | 23.45% | 21.88% | -2.74% | 0 | 0.0 |

Liquidity: real Kalshi NHL spread legs median volume 37636 contracts (fav spread) / 11155 (dog spread); 0.0% of games had fav-spread volume < 100. NBA Kalshi snapshot top-of-book median bid size on fav -3.5 = 3564 contracts, ask size on fav -2.5 = 20207 contracts, median -3.5 volume = 4329. NFL HOU@PHI fav -3.5 top-of-book bid size = 5487 contracts. Capacity is not the binding constraint: the edge is negative before size.

## 5. Verdict & why

- **REJECTED**. No sport/sample has a positive post-fee ROI from the never-$0 middle. Across real Kalshi NHL quotes (n=435) ROI is -2.74% (95% CI [-0.0573, 0.0032]); across real closing sportsbook/DK prices with Kalshi taker fees, NFL 3.5 ROI=-6.21%, NBA 3.5 ROI=-7.55%, NHL ROI=-5.83%.
- At no-vig fair prices, Cost(Fav ML + Dog + spread) = 1 + P(corridor) by construction. Any taker crosses the spread (~1-2c per leg on Kalshi) and pays 1-2c fee per leg (~3-4c per pair), while the corridor probability is only ~7-12% (NFL), ~6-11% (NBA), ~22% (NHL). The vig/fee wedge exceeds any observed mispricing.
- Walk-forward bucket rule (`cost-1 < train P_hat - 1c`) selects 0 NHL Kalshi trades, 33 NFL 3.5 trades (net $-2.16; +$0.40 in 2024, -$2.56 in 2025, 0 trades in 2026), 0 NBA 3.5 trades, and 0 NBA snapshot pair trades. The market already prices the key number: real Kalshi NBA exact-3 implied mid ~3.38% vs train/realized ~3.28%; NFL exact-3 spike is real but the ladder/bettor pays crossing cost + fees above it.
- Maker (zero-fee) is not claimed: the standard series maker rate is 0.0, but guardrail 3 requires a `shadow_quotes.db` fill-conditional adverse-selection simulation, and that database was absent. Even the fee-free raw ask spread on the Kalshi NHL sample is only 0.0053 per pair before adverse selection (within noise).

Artifacts: `ext006_kalshi_key_number_middle.py`, `ext006_kalshi_key_number_middle.json`, `ext006_kalshi_key_number_middle.md` (all in `research/freebuff_runs/`). No raw prediction dumps retained.
