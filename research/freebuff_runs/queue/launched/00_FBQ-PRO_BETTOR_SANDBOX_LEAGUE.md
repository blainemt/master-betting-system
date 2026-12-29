# 00_FBQ-PRO_BETTOR_SANDBOX_LEAGUE: Build the Pro Bettor Paper-Trading Sandbox League + Tool/Philosopher Scouts

## Goal
Build an isolated, zero-Grok-token multi-agent sandbox (`research/sandbox_league/`) running on Freebuff / Agent37 Tier 2 / DAEX where distinct named "career sports bettor" agents compete to build the most profitable, real-fee betting systems — and we harvest the top performers' strategies for Blaine's review.

## Hard Safety Locks
- **100% PAPER / HISTORICAL SIMULATION ONLY:** Zero live bets, zero edits to live production code (`game_model.py`, `picks.py`, live placers).
- **Protected DBs sealed:** NEVER open `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, or `:8787`. Use strictly read-only `data/odds_hist.db` (`uri=True`, `?mode=ro`, `PRAGMA query_only = ON`) with `max_date <= 2026-12-26` (Dec 27+ and Dec 28–Feb 25 final holdout stay unopened).
- Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB); exact Kalshi fee math; `*PROT` enabled on player props.

## 1. The Pro Bettor Paper-Trading League (6 Independent Career Pods)
Each named pod starts with a **$1,000 paper bankroll**, treats betting as its business/career, and builds/iterates its own isolated strategy file under `research/sandbox_league/pods/<pod_name>/`:
1. **Marcus (Positive-Correlation Stacker):** Hunts same-game positive-correlation pairs (NFL QB+WR, NBA pace/assist+scorer, NHL goalie+Under, MLB pitcher+Under) where joint hit-rate beats RFQ haircut.
2. **Elena (1Q / 1H Script Sniper):** Specializes in 1st-quarter / 1st-half mispricings (NBA Q1 starter-minute locks, NFL scripted opening drives, MLB 1st-time-through-order).
3. **Victor (Blowout-Adjusted Floor Grinder):** Builds 85–95%+ `*PROT` star floor parlays filtered heavily for Q4 blowout-benching risk and trailing-team scripts.
4. **Kai (Sharp-Velocity & Stale-Line Arb):** Exploits rapid consensus line moves on sharp books vs. lagging Kalshi quotes.
5. **Nadia (Tail-Total & Goalie/Pitcher Specialist):** Pairs extreme high-hit-rate NO/Under tail totals (filtered by goalies, xG, refs, weather, umpires) with uncorrelated floors.
6. **Theo (Microstructure & Contrarian Quant):** Explores non-consensus cross-domain edges (foul-trouble survival hazards, circadian/travel decay, lineup-graph absences).

## 2. Shared Leaderboard & Darwinian "Elections"
- Track every pod in `research/sandbox_league/LEADERBOARD.md` and `leaderboard.jsonl`: Paper Bankroll ($), Real-Fee ROI, OOS t-stat, CLV, Max Drawdown, and Multiple-Testing Count.
- **Weekly Election / Compute Allocation:** Pods pitch their strongest discovery; **Maya (Red-Team Auditor)** stress-tests every claim, and the pod with the highest verified OOS risk-adjusted return wins "Lead Strategist" status (getting priority Agent37/Runpod compute and staging its top signal into `research/dreamer/PAPER_TEST_READY.md` for Blaine's approval).

## 3. Sandbox Support Roles
- **The Betting Philosopher (Sora's weekly deep pass):** Challenges our deepest unspoken assumptions (e.g., bankroll sizing, leg count vs. payout curve, cash-out timing, where Kalshi makers are structurally blind).
- **The Tool & Dataset Scout:** Continuously scours GitHub, PyPI, open sports-data APIs, and quant libraries for new free/cheap tools, faster simulators, and clean datasets, logging actionable finds in `research/sandbox_league/TOOL_SCOUT.md`.

## Deliverables
1. Working sandbox harness (`research/sandbox_league/league_runner.py`) + initial 6 pod configs and dry-run producing the first `LEADERBOARD.md` and `TOOL_SCOUT.md`.
2. Zero-Grok recurring run hook so the league evaluates and updates automatically alongside Freebuff/DAEX.

## 4. Five Additional Agent Sandboxes (Added Dec 27, 2026)
Build modular sandbox modes inside `research/sandbox_league/arenas/` (all 100% paper/historical, zero Grok usage, strict `max_date <= 2026-12-26` holdout lock):
1. **Sportsbook vs. Sharp-Bettor Arena (`arena_book_vs_sharp.py`):** Adversarial two-sided game where Bookmaker agents set synthetic alt-lines + RFQ correlation haircuts and Sharp agents hunt pricing blind spots; log exploitable pricing-rule flaws to `arenas/BOOK_VS_SHARP_FINDINGS.md`.
2. **The Betting Courtroom (`arena_courtroom.py`):** Structured Prosecutor vs. Defense vs. Judge trial for every candidate strategy before it can enter `PAPER_TEST_READY.md`, outputting a verdict (`PROMOTE` / `FIX` / `KILL`) with exact evidence.
3. **Time-Machine Replay Dojo (`arena_replay_dojo.py`):** Blind historical slate replays (chaotic injury/blowout/weather slates) testing pregame selection and simulated early cash-out vs. hold decisions.
4. **Genetic Mutation Lab (`arena_genetic_lab.py`):** Crossbreeds top-performing Pro Bettor pods, mutates features/filters, culls the bottom 50% on real-fee OOS performance, and logs surviving offspring in `arenas/GENETIC_LINEAGE.md`.
5. **Bug-Bounty & Edge-Case Hunter (`arena_bug_bounty.py`):** Adversarial bounty board where agents score points solely for catching math/fee/leakage bugs or unmodeled edge cases (late scratches, goalie swaps, ref/umpire/altitude anomalies), logged to `arenas/BUG_BOUNTY_LOG.md`.

## 5. 10,000-Agent Vectorized Scale on Agent37 & Runpod GPU (Blaine Directive — Dec 27, 2026)
- Do NOT stop at 6 individual strategies. Treat the 6 named leads (`Marcus`, `Elena`, `Victor`, `Kai`, `Nadia`, `Theo`) as **division captains**, each spawning and evolving **1,000+ lightweight vectorized Python strategy-agents** (6,000–10,000 competing agents total) inside Agent37 Tier 2 (200 GB RAM) and Runpod GPU (PyTorch/CUDA tensorized backtests & Monte Carlo).
- Cull the bottom 90% each generation on real-fee OOS PnL + Maya's FDR/Bonferroni multiple-testing gate, crossbreed the top 1%, and surface ONLY the top cluster survivors into `LEADERBOARD.md` and `PAPER_TEST_READY.md` for Blaine's sign-off.
