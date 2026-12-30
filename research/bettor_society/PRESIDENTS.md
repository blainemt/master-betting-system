# Elected Presidents of the Bettor Republic (GB-210)

**Compute:** NVIDIA A40 GPU (Runpod pod `tnxn88y9pb1y45`, 47.7 GB VRAM, PyTorch CUDA)  
**Population:** 2,048 simulated bettor agents per sportxmarket across 8 ideological parties (**36,864 total agents** across 18 societies)  
**Integrity:** Strictly nested walk-forward (train_eras < val_era < test_era). Elections occur ONLY on unseen val_era; governing accuracy is measured ONLY on strictly unseen future test_era. Holdout (>= 2026-12-28) untouched (0 rows loaded).

## Elected Presidents Summary (All 18 SportxMarket Societies)

| Society | Test Eras | OOS N | Dominant Elected Party | Top Party Wins | Mean Alpha (Mkt Blend) | Pres 100% OOS | Pres 35% OOS | Parl 100% OOS | Parl 35% OOS |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|
| **NBA_ML** | 10 | 12,031 | `MINUTES_ROLE_HAWK` | MINUTES:8, SHARP:2 | +1.20 | 64.78% | 75.52% | 66.00% | 76.92% |
| **NBA_SPREAD** | 9 | 11,339 | `MINUTES_ROLE_HAWK` | MINUTES:4, FORM:2, SHARP:1 | +0.11 | 49.17% | 49.38% | 49.84% | 50.06% |
| **NBA_TOTAL** | 9 | 11,392 | `SHARP_MARKET_FOLLOWER` | SHARP:3, MATCHUP:2, MINUTES:2 | +0.44 | 50.08% | 50.71% | 50.65% | 51.19% |
| **NFL_SPREAD** | 10 | 2,623 | `FORM_MOMENTUM_HUNTER` | FORM:3, MINUTES:2, SHARP:2 | +0.27 | 51.51% | 52.61% | 51.47% | 51.53% |
| **NFL_TOTAL** | 10 | 2,711 | `SHARP_MARKET_FOLLOWER` | SHARP:3, FORM:2, CONTRARIAN:2 | +0.24 | 50.65% | 51.11% | 51.31% | 51.21% |
| **NFL_ML** | 10 | 2,733 | `MINUTES_ROLE_HAWK` | MINUTES:3, CONTRARIAN:2, FORM:2 | +0.49 | 66.78% | 78.37% | 66.81% | 78.68% |
| **NHL_ML** | 10 | 12,488 | `FORM_MOMENTUM_HUNTER` | FORM:4, SHARP:3, MINUTES:2 | +0.27 | 56.60% | 63.10% | 56.97% | 63.26% |
| **NHL_TOTAL** | 10 | 11,646 | `CONTRARIAN_FADER` | CONTRARIAN:3, SHARP:2, MATCHUP:1 | +0.22 | 50.00% | 51.40% | 50.30% | 51.32% |
| **NCAAB_SPREAD** | 5 | 13,703 | `SHARP_MARKET_FOLLOWER` | SHARP:2, FORM:1, CALIBRATION:1 | +0.49 | 50.84% | 50.25% | 51.42% | 50.60% |
| **NCAAB_TOTAL** | 5 | 13,724 | `SHARP_MARKET_FOLLOWER` | SHARP:2, SIDE:2, FORM:1 | +0.44 | 49.88% | 49.72% | 49.74% | 49.28% |
| **NCAAB_ML** | 8 | 43,810 | `MINUTES_ROLE_HAWK` | MINUTES:6, MATCHUP:1, SHARP:1 | +1.04 | 72.70% | 87.67% | 72.89% | 88.24% |
| **NCAAF_ML** | 10 | 27,172 | `MATCHUP_NERD` | MATCHUP:5, MINUTES:3, SHARP:2 | +0.58 | 70.54% | 84.11% | 70.51% | 83.86% |
| **NCAAF_SPREAD** | 4 | 2,058 | `SIDE_FIRST_PURIST` | SIDE:2, MATCHUP:1, SHARP:1 | +0.51 | 51.94% | 54.44% | 52.24% | 53.33% |
| **MLB_ML** | 10 | 22,764 | `TAIL_ALT_HUNTER` | TAIL:3, CONTRARIAN:3, MATCHUP:1 | +1.11 | 55.29% | 59.18% | 55.25% | 59.65% |
| **NBA_PROP_PTS** | 10 | 16,380 | `SHARP_MARKET_FOLLOWER` | SHARP:2, TAIL:2, SIDE:1 | +1.30 | 52.09% | 54.84% | 52.89% | 54.72% |
| **NBA_PROP_REB** | 10 | 16,509 | `FORM_MOMENTUM_HUNTER` | FORM:3, SIDE:3, MINUTES:1 | +1.24 | 56.84% | 60.87% | 56.59% | 60.73% |
| **NBA_PROP_AST** | 10 | 15,729 | `SHARP_MARKET_FOLLOWER` | SHARP:4, FORM:3, SIDE:1 | +1.39 | 56.01% | 59.56% | 55.97% | 59.98% |
| **NBA_PROP_3PM** | 10 | 15,068 | `TAIL_ALT_HUNTER` | TAIL:3, MINUTES:3, FORM:2 | +1.32 | 57.49% | 63.84% | 57.85% | 64.54% |

## Global Party Electoral Leaderboard (Across All Season Elections)

| Ideological Party | Presidential Elections Won | Share | Strategic Archetype |
|---|---:|---:|---|
| `MINUTES_ROLE_HAWK` | 39 | 24.4% | Prioritizes playing time floor, starter role, rest/b2b, vacated minutes, blowout risk |
| `SHARP_MARKET_FOLLOWER` | 35 | 21.9% | High weight on closing/opening moves, sharp-vs-soft divergence, liquidity (nbooks, low vig) |
| `FORM_MOMENTUM_HUNTER` | 25 | 15.6% | Captures short-window L4/L5 vs L10/L20 acceleration and recent efficiency surge |
| `CONTRARIAN_FADER` | 17 | 10.6% | Negative market blend; fades overheated public/recent form for regression spots |
| `SIDE_FIRST_PURIST` | 14 | 8.8% | Maximizes clean main-line directional edge before mapping to alt rungs |
| `MATCHUP_NERD` | 13 | 8.1% | Emphasizes off/def rating clashes, pace/tempo, EPA/xG, shot-science, DvP, officials |
| `TAIL_ALT_HUNTER` | 13 | 8.1% | Optimizes side-first directional conviction specifically for ~0.87-0.92 alt-line survival |
| `CALIBRATION_QUANT` | 4 | 2.5% | Heavy L2 regularization, strict Brier/log-loss discipline |
