# 00_FBQ-SPORTSBOOK_PRICING_ENGINE_REVERSE_ENG: Reverse-Engineer & Continuously Monitor Sportsbook / Kalshi RFQ Pricing Engines

## Owner: Kai (Execution, RFQ & Cash-Out Team) + Devon (Alpha/Sim) + Maya (Audit)
## Goal
Reverse-engineer the exact mathematical shortcuts sportsbooks and Kalshi RFQ market makers use to price alt lines, player prop rungs, 1Q/1H splits, and same-game/multi-game parlay correlation haircuts — AND build a **continuous zero-Grok drift monitor** so we immediately detect whenever books change their pricing models and stay one step ahead.

## Hard Safety Locks
- **Research & monitoring only** (zero live bets, zero edits to live code).
- **Protected DBs sealed:** NEVER open `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, or `:8787`. Strictly read-only `data/odds_hist.db` (`uri=True`, `?mode=ro`, `PRAGMA query_only = ON`, `max_date <= 2026-12-26`) + read-only `data/real_kalshi_combos.jsonl` & `data/real_bets/` receipts.

## 1. Reverse-Engineering Targets
1. **Alt-Line Extrapolation Shortcuts:** Fit which parametric distributions (Normal, Poisson, NegBin, LogNormal) sportsbooks and Kalshi use to extrapolate 85–95%+ alt floors/ceilings from the main line, and measure exact tail-error residuals (where true empirical distributions have fatter/thinner tails than the book's shortcut).
2. **Kalshi RFQ Correlation-Haircut Model:** Using our logged RFQ quotes/receipts, reverse-engineer how Kalshi's RFQ makers discount multi-leg payouts (by leg count, same-game vs. cross-game, sport, prop type, and `*PROT` flag) vs. true empirical joint probability.
3. **Originator-to-Follower Repricing Lag:** Measure which sharp originators (Pinnacle/Circa/consensus) move first on injury/goalie/lineup news and how many minutes Kalshi / Dabble / retail books lag behind.
4. **1Q / 1H Fractional Scaling Shortcuts:** Test whether books derive 1Q/1H lines with crude constant fractions of full-game lines instead of true period-specific starter-minute/script distributions.

## 2. Continuous Pricing-Drift Monitor (`research/rfq_monitor/pricing_drift_monitor.py`)
- Lightweight zero-Grok daily/recurring monitor that tracks rolling changes in:
  - Kalshi RFQ effective multiplier & haircut per leg-count / sport / correlation type
  - Alt-rung tail mispricing residuals & originator-to-Kalshi lag times
- Alerts in `research/rfq_monitor/PRICING_DRIFT_REPORT.md` (picked up by Blaine's 8:00 AM PT Morning Brief) whenever a book tightens an old edge or opens a new pricing blind spot so our pods adapt automatically.

## 3. Institutional "Ins & Outs of Sportsbooks" Playbook (`research/rfq_monitor/SPORTSBOOK_ARCHITECTURE_PLAYBOOK.md`)
Nadia (Intel/Scanner) + Kai (Execution/RFQ) must also compile and continuously update a deep operational playbook on how sportsbooks & exchanges actually run behind the scenes:
- **Odds-Feed Supply Chain:** Which books/apps share underlying pricing engines (e.g., Swish Analytics for props, Angstrom for SGPs, Sportradar/Genius/Kambi feeds) vs. true sharp originators (Pinnacle, Circa, Bookmaker, Kris) — exposing shared blind spots and exact lead-lag chains.
- **Risk-Desk & Liability Mechanics:** How books shade lines toward public bias (stars, overs, big favorites), when exposure caps trigger on alt rungs, and how Kalshi RFQ market makers manage inventory/skew before and during games.
- **Parlay & SGP Margin Architecture:** Where books bury vig (high-vig popular overs vs. low-vig unpopular unders/alt tails) and how exchange/DFS structures (Kalshi `*PROT` RFQ + Dabble 16-leg fixed multipliers) differ structurally from retail sportsbooks so we stay ahead as we scale bankroll.
