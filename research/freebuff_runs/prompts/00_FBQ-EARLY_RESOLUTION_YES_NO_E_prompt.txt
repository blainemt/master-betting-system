# 00_FBQ-EARLY_RESOLUTION_YES_NO_EE2: Early-Resolution YES Floors & Extreme Early-NO Ceilings Across All 6 Sports

## Owner: Elena (1Q/1H Script Sniper) + Devon (Alpha/Sim) + Kai (RFQ/Cash-Out) + Maya (6-Gate Audit)
## Goal
Apply full **EE² (5-Axis Extrapolation)** to early-period markets (NBA/NCAAB 1Q & 1H, NFL/NCAAF 1Q & 1H, NHL 1P, MLB F1/F3/F5) across BOTH sides — **high-hit-rate Early-YES floors** AND **extreme Early-NO ceilings** — to eliminate Q4 blowout risk, exploit book fractional-scaling shortcuts, and boost early-game live cash-out value.

## Hard Safety Locks
- Research & isolated backtest only (`max_date <= 2026-12-26`, strictly read-only `data/odds_hist.db`; NEVER open `master.db`, `pm.db`, `snapshots.db`, `:8787`, or edit live code).
- Enforce Maya's **6-Gate Zero-False-Positives Iron Wall** (50k–250k smart Stage-1 grid -> top 50–100 clusters -> Stage-2 sim -> exact Kalshi fees + 1–2¢ slippage -> FDR/Deflated Sharpe `t >= 3.0`).

## EE² Five-Axis Test Matrix
1. **Horizontal (All 6 Sports, Both YES & NO):**
   - **NBA / NCAAB (1Q & 1H):** `*PROT YES` starter floors (`2+ REB`, `1+ AST`, `4+ PTS` on locked Q1/1H minute starters) + extreme `NO` ceilings (`NO 10+/12+ REB`, `NO 5+ 3PM`, `NO 20+ PTS` in 1H in slow-pace/tough matchups).
   - **NFL / NCAAF (1Q & 1H):** Scripted opening-drive `YES` floors (`1+ REC` / `10+ YDS` WR1/TE1, `25+ PASS YDS` QB) + extreme `NO` ceilings (`NO 100+ RUSH YDS`, `NO 2+ TDs` in 1Q/1H).
   - **NHL (1P):** `1+ SOG` on high-volume 1st-line/PP1 forwards + `NO` extreme 1P goal/point ceilings & `NO Over 3.5` 1P goals in elite goalie matchups.
   - **MLB (F1 / F3 / F5):** Ace starter 1st-time-through-the-order `2+ Ks` / NRFI / F5 Unders + `NO` extreme early hit/HR ceilings.
2. **Vertical (Stack Integration):** Measure how mixing early-resolving legs into 50x–1000x parlays shifts **halftime live cash-out EV curves** (Kai) and **5-ticket ladder portfolio variance**.
3. **Mirror / Inverse:** Where public overbets early-game fireworks (star Q1 scoring / 1Q overs), test the mirror `NO` ceiling / slow-start under side.
4. **Book Shortcut Reverse-Engineering:** Quantify exact tail error where books scale full-game distributions linearly (0.25x / 0.50x) vs. true empirical 1Q/1H/1P/F5 compressed-time distributions.
5. **Automation:** Stage any surviving `t >= 3.0` real-fee early-resolution templates into `research/dreamer/PAPER_TEST_READY.md` for Blaine's sign-off.
