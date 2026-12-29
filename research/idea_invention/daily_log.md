# Daily Autonomous Alpha & Idea Invention Log

---

## 2026-12-26 (05:57 AM PT) — Run #1

### 1. Context & Bottleneck Audit
- **Dec 25 Final Post-Mortem (`research/results_grading/dec25_final_postmortem.md`)**:
  - Realized P&L: **+$421.67** overall (+$478.10 bot across 25 tickets; 3 cashed-out 45/50-leg tickets netted +$530.80 before Derrick Jones Jr. 3+ steals NO missed at 3 steals).
  - **Game lines went 75/75 (100.0%, +11.9 pp vs ask)** while **NBA player props lagged**: NBA steals/blocks 75.0% (-13.6 pp vs ask), `KXNBA3PT` 79.0% (-6.0 pp vs ask), `KXNBAPTS` 81.3% (-1.9 pp vs ask).
  - **Cross-ticket concentration**: Giannis 8+ REB YES killed 10 tickets; DJJ 8+ REB NO killed 8 tickets; DJJ 3+ STL NO killed all 3 cashed-out tickets.
  - **Inclusive-boundary exact hits**: 4 of 7 unique NO misses landed *exact* on the inclusive threshold (DJJ 3 stl, DJJ 8 reb, Jokic 14 ast, JSN 9 rec).
  - **Live-priced ask-copy failure**: Several misses (Jaylen Brown 4+ reb, Josh Allen 30+ rush yds, Ziaire Williams 5+ pts) copied the live ask with zero independent model edge.
- **Forward Tracker (`research/forward_tracker/report_2026-12-26.md`)**:
  - 31,249 graded unique legs across 955 games; **389 scalar voids** (363 NBA, 26 NHL) settled at DNP fair-price (not refunded), creating a guaranteed **-13.95/contract (~-3.6c/void)** hidden tax.
- **Recent Claude Architect & Freebuff State**:
  - `CLA-001` (cash-out audit), `CLA-002` (copula spec: marginals matter ~10× more than correlations), `CLA-005` (OV-1 option-value cash-out redesign; live auto-cash-out remains LOCKED OFF) completed; `CLA-003` running; `CLA-004` queued.
  - Freebuff queue at `FBQ-702` / `SCRIBD-B08` (36 queued, 1 running).
- **Newly Unlocked Data Feeds (Dec 26)**:
  - The Odds API 5M credits/mo, Basketball Index, Cleaning the Glass, Evolving-Hockey, PFF+, KenPom, ASAP Sports/pressers, Firecrawl Particle (audio podcasts).

### 2. Originated Ideas (7 Fresh Cross-Domain Ideas Across All 5 Angles)

| ID | Angle | Idea Title | EV Lift (1-10) | Impl Cost (1-10) | Leverage (EV/Cost) | Dedup Status | Action |
|---|---|---|---:|---:|---:|---|---|
| `IDEA-2026-12-26-01` | (a) Kalshi Microstructure | **Scalar-Void DNP Fair-Price Tax & Pre-Tip Scratch-Risk Pricing Wedge** — model `P(DNP | tag, B2B, spread, coach) * (ask + fee - E[scalar])` as a hard YES haircut/veto and test GTD/B2B NO pricing wedge. | 8.5 | 3.0 | **2.83** | Fresh (0 dupes) | **Queued -> `FBQ-703`** |
| `IDEA-2026-12-26-06` | (d) Portfolio / Ladder Construction | **Anti-Fragile Cross-Ticket Ladder Diversifier & Inclusive-Boundary Point-Mass NO-Leg Penalty** — submodular exposure-capped 10/15/20/25-pick ladder optimizer + discrete PMF `P(X=k)` penalty on low-count NO legs. | 9.0 | 3.5 | **2.57** | Fresh (extends CLA-002) | **Queued -> `FBQ-704`** |
| `IDEA-2026-12-26-03` | (b) Cross-Sport Stats + (a) Microstructure | **Cross-Sport Dispersion & New-Feed Architecture Spec** — unify Odds API 5M sharp-book steam lag + KenPom/CTG/BBall-Index/PFF+/Evolving-Hockey *tail-variance* (not just mean) modeling for 80–93% alt-rungs across NBA/NFL/NHL/NCAAB/NCAAF/MLB. | 9.5 | 4.5 | **2.11** | Fresh (new Dec 26 feeds) | **Queued -> `CLA-006`** |
| `IDEA-2026-12-26-04` | (a) Kalshi Microstructure / Steam Lag | **Sharp-Book Steam-to-Kalshi Stale-Rung Arbitrage (Odds API 5M)** — poll Pinnacle/Circa main lines & prop medians every 30–60s; detect >=1.0-pt/unit steam moves and exploit 2–15 min repricing lag on Kalshi 75–93c alt-rungs (and eliminate ask-copy live bets). | 9.0 | 4.5 | **2.00** | Fresh (distinct from FBQ-686 news lag) | Folded into `CLA-006` spec; next Freebuff wave |
| `IDEA-2026-12-26-02` | (b) Cross-Sport Stats (NBA) | **CTG Garbage-Time-Filtered Shot-Location & BBall-Index Matchup Distribution Shift** — target corner-3 suppression, screen navigation, and blowout 4Q starter-benching tails to fix `KXNBA3PT` (-6.0pp) & `KXNBAPTS` (-1.9pp) misses. | 8.5 | 4.5 | **1.89** | Fresh (new Dec 26 feeds) | Folded into `CLA-006` spec; next Freebuff wave |
| `IDEA-2026-12-26-07` | (e) Compute / Tooling Speedups | **Zero-Grok-Token DuckDB/Parquet Feature Store & Vectorized Walk-Forward Harness** — pre-joined ET slate-date store + reusable `wf_eval.py` (ceil-fee, game-clustered CIs, scalar-void accounting) for 5–10× faster Freebuff/OpenCode runs. | 8.0 | 4.5 | **1.78** | Fresh (0 dupes) | Backlog (next tooling sprint) |
| `IDEA-2026-12-26-05` | (c) Unstructured / Behavioral / Physical | **ASAP Sports & Firecrawl Particle Pre-Tip Minutes-Cap & Rotation-Shift Extractor** — extract structured `(player, minutes_cap_est, role_delta, ts_et)` tuples from shootaround pressers & beat podcasts as a YES-leg veto and orthogonal feature. | 7.5 | 5.0 | **1.50** | Fresh (distinct from FBQ-697..702) | Backlog (after Firecrawl Particle ingestion check) |

### 3. Promoted Queue Additions
1. **Freebuff `FBQ-703`** (`research/freebuff_runs/queue/FBQ-703_scalar_void_dnp_fair_price_tax_wedge.txt`) — Priority 1.
2. **Freebuff `FBQ-704`** (`research/freebuff_runs/queue/FBQ-704_antifragile_ladder_diversifier_and_inclusive_boundary_no_penalty.txt`) — Priority 1.
3. **Claude Architect `CLA-006`** (`research/claude_architect/queue.json`) — Priority 3 architecture spec covering the Dec 26 new data feeds (Odds API 5M steam-to-Kalshi stale-rung lag + KenPom/CTG/BBall-Index/PFF+/Evolving-Hockey variance-compression alt-rung modeling).

### 4. Safety & Guardrail Verification
- Live databases (`master.db`, `pm.db`, `snapshots.db`): **NOT opened**.
- `git push`: **NOT run**.
- Live auto-cash-out: **NOT enabled** (remains locked off).
