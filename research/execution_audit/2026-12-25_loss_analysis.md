# 2026-12-25 Loss Analysis (Final — 25/25 Bot Tickets Settled/Closed, 790/795 Legs Graded, 5 Scalar Voids)

Generated Dec 26, 2026 ~9:55 AM PT (America/Los_Angeles) by Kalshi Market Scout (read-only).
Sources: `research/execution_audit/2026-12-25.json`, `research/execution_audit/2026-12-25_leg_grades.json` (public Kalshi API, read-only), `data/real_kalshi_combos.jsonl`.

## 1. Headline Summary (Final)

- **Bot tickets audited:** 25 fills ($46.75 staked, 795 leg instances, 294 unique markets).
  - **3/25 tickets cashed out early for profit** (`D25W4_45`, `D25W4_45_PROT`, `D25W5_90PLUS`, sold 8:50–8:55 PM PT before `DEN@GSW` finished):
    - **Bot-only realized P&L across all 25 tickets:** **+$248.17** ($46.75 staked; +$283.49 net on the 3 cashed-out bot tickets minus -$35.32 on 22 lost tickets).
    - **Total realized P&L including Blaine's manual extra fills on `D25W4_45_PROT`** (1,044.88 ct sold vs 336.44 bot ct): **+$530.80** across the 3 cashed-out tickets ($549.71 proceeds on $18.92 stake).
    - **Crucial counterfactual:** All 3 cashed-out tickets **would have settled LOST by 1 single leg** (`Derrick Jones Jr.: 3+ steals [NO]`, ask 0.90) had they been held to settlement. Cashing out saved +$549.71 in total proceeds (+$283.49 bot-only P&L).
  - **22/25 tickets settled LOST** (-$35.32 bot stake).
- **Execution audit accounting fix:** Fixed `execution_audit.py` to read `event == "close"` rows and compute realized cash-out P&L (`(revenue / contracts) * C - stake`, labeled `CASHED OUT`) rather than crediting full $1.00/contract payout (which had overstated Dec 25 bot P&L by +$455.52).
- **Final leg performance (790 graded / 5 scalar voids / 0 ungraded):**
  - **Overall:** 709/790 = **89.75%** vs 86.23% mean ask (**+3.52 pp**).
  - **NO legs (`NO_REG`):** **438/460 = 95.22%** vs 87.01% ask (**+8.21 pp**). Unique pregame NO: **149/156 = 95.51%** vs 87.59% ask (**+7.92 pp**).
  - **YES legs (all):** **271/330 = 82.12%** vs 85.14% ask (**-3.02 pp**).
    - `YES_PROT`: 143/173 = **82.66%** vs 88.00% ask (**-5.34 pp**); unique pregame 55/63 = **87.30%** vs 88.60% ask (**-1.30 pp**).
    - `YES_REG`: 128/157 = **81.53%** vs 81.98% ask (**-0.45 pp**); unique pregame 47/55 = **85.45%** vs 82.36% ask (**+3.09 pp**).
  - **NO vs YES gap:** **+13.10 pp** overall (95.22% vs 82.12%), **+8.97 pp** on unique pregame legs (95.51% vs 86.44%).
  - **Live legs:** 15/18 = **83.33%** vs 88.22% ask (**-4.89 pp**); all 3 live misses used `model_source: "live_market_price"` (`model_p == side_ask`, zero edge).
  - **Total missed leg instances:** 81 across 25 tickets (59 YES, 22 NO): `26DEC25OKCMIN` (32), `26DEC25MIABOS` (20), `26DEC25DENGSW` (17), `26DEC25LARSEA` (9), `26DEC25PHILAL` (2), `26DEC25BUFDEN` (1).
- **Execution drag:** Only **5/25 fills (20%)** cleared the 0.85 `fill/fair` target (all 5 were morning `D25_*` <25x tickets). All 13 afternoon/evening fills were **0/13 >= 0.85** (range 0.121–0.684). Total EV given up vs posted quotes across the 25 fills: **$20.20 on $46.75 staked (43.2%)**.

## 2. Wave-by-Wave Breakdown

### A. Morning wave (`bet_placer`, 10:40–11:00 PT) — 12/12 lost, -$17.95
- **Every single miss (27/27 = 100%) was a `YES_PROT` leg** (`MIABOS`: 20, `OKCMIN`: 7).
- **Single-leg concentration:** `Giannis Antetokounmpo: 8+ rebounds` PROT YES (ask 0.90, `model_p` 0.9401, final 7) killed **10 of 12 tickets**, including being the **sole miss** on 4 of 5 `D25_*` ladder tickets (`D25_50`, `D25_100`, `D25_500`, `D25_1000`).
- **`model_p < side_ask` gate violations:** **7 of 27 misses (25.9%)** violated strict `model_p >= side_ask`:
  - `Davion Mitchell: 4+ assists` PROT YES (ask 0.95, `model_p` 0.9115, final 2) — 3 tickets (`D25A_250`, `D25B_100`, `D25C_MAX`).
  - `Klay Thompson: 2+ threes` PROT YES (ask 0.85, `model_p` 0.8487, final 0) — 3 tickets (`D25A_100`, `D25A_250`, `D25A_500`).
  - `Paul George: 10+ points` PROT YES (ask 0.94, `model_p` 0.9040, final 6) — 1 ticket (`D25C_MAX`).
- **Other `YES_PROT` misses:** `Kenrich Williams: 5+ points` (ask 0.85, model 0.8709 — 4 tickets), `Bennett Stirtz: 5+ points` (ask 0.80, model 0.8430 — 3 tickets, sole miss on `D25A_50`), `Klay Thompson: 10+ PRA` (ask 0.87–0.88, model 0.8815 — 3 tickets).
- **Execution:** 5/12 cleared 0.85 `fill/fair` (`D25_50..1000` at 0.959–0.996); 0/7 `D25A/B/C` cleared 0.85 (0.234–0.808).

### B. Wave 3 pregame (`bp66/d25w3_wave.py`, 15:04–15:06 PT) — 3/3 lost, -$2.97
- **0/3 cleared 0.85 `fill/fair`** (0.485, 0.285, 0.352; median 0.352).
- **Severe same-player multi-stat YES stacking on OKC bench/role players (`26DEC25OKCMIN`):**
  - `D25W3_100` (22L, ff 0.485, 5 misses): `OKCBSTIRTZ14` missed **3 correlated stats on the same ticket** (`5+ PTS`, `1+ 3PT`, `10+ PRA`) + `OKCKWILLIAMSSF` `1+ 3PT` + 1 late NO miss.
  - `D25W3_250` (25L, ff 0.285, 3 misses): `OKCKWILLIAMSSF` `5+ PTS` + `OKCAMARA15` `2+ AST` + 1 late NO miss.
  - `D25W3_500` (27L, ff 0.352, 8 misses): `OKCBSTIRTZ14` missed **3 correlated stats** (`5+ PTS`, `10+ PRA`, `2+ REB`) + `OKCKWILLIAMSSF` missed **2 correlated stats** (`5+ PTS`, `1+ 3PT`) + `OKCAMARA15` `2+ AST` + 2 late NO misses.

### C. Wave 3 live mix (`bp68/live_mix`, 15:16 PT) — 3/3 lost, -$4.38
- **0/3 cleared 0.85 `fill/fair`** (0.219, 0.379, **0.121** — `D25W3_1000` gave up 87.9% of fair EV at execution).
- Same `26DEC25OKCMIN` bench YES stacking plus **3 live YES misses** (`model_source: "live_market_price"`, `model_p == side_ask`): `Jaylen Brown 4+ REB` (ask 0.93, final 3), `Ziaire Williams 5+ PTS` (ask 0.88, final 4), `Josh Allen 30+ RSHYDS` (ask 0.84, final 25), plus late `LARSEA`/`DENGSW` NO misses (`Jaxon Smith-Njigba 9+ REC [NO]`, `Derrick Jones Jr. 8+ REB [NO]`).

### D. Wave 4 & 5 (`bp69/w4_place_all.py` & `Bet Placer`, 16:40–17:06 PT) — 3/7 cashed out (+$283.49 bot net), 4/7 lost (-$10.02 bot net)
- **Execution:** **0/7 cleared 0.85 `fill/fair`** (range 0.427–0.684; EV given up on these 7 bot tickets = **$10.37 on $21.45 staked**).
- **100% of Wave 4/5 leg misses (15/15 instances) were `NO_REG` legs**, and **11/15 (73.3%) had zero modeled edge (`model_p == side_ask` or `model_p = None`)**:
  - **3 cashed-out tickets (all would have lost by 1 single leg at settlement):**
    - `D25W4_45` (45L, ff 0.513, cashed out at $0.420 for **+$97.04** bot P&L): sole settlement miss = `Derrick Jones Jr.: 3+ steals [NO]` (ask 0.90, `model_p` 0.90 — zero edge).
    - `D25W4_45_PROT` (45L, ff 0.530, cashed out at $0.376 for **+$117.02** bot-only / +$364.27 total): sole settlement miss = `Derrick Jones Jr.: 3+ steals [NO]` (ask 0.90, `model_p` 0.90 — zero edge).
    - `D25W5_90PLUS` (50L, ff 0.523, cashed out at $0.463 for **+$69.43** bot P&L): sole settlement miss = `Derrick Jones Jr.: 3+ steals [NO]` (ask 0.90, `model_p` None — unmodeled filler).
  - **4 lost tickets:**
    - `D25W4_35` & `D25W4_35_PROT` (35L each, ff 0.598 / 0.684, 2 misses each): `Derrick Jones Jr.: 8+ rebounds [NO]` (ask 0.85, `model_p` 0.858) + `Emanuel Wilson: 90+ rushing yards [NO]` (ask 0.87, `model_p` 0.87 — zero edge).
    - `D25W4_50` & `D25W4_50_PROT` (50L each, ff 0.427 / 0.449, 4 misses each): `Derrick Jones Jr.: 8+ rebounds [NO]` (ask 0.85, `model_p` 0.858) + `Kyren Williams: 5+ receptions [NO]` (ask 0.86, `model_p` 0.86 — zero edge) + `Nikola Jokić: 14+ assists [NO]` (ask 0.91, `model_p` 0.91 — zero edge) + `Emanuel Wilson: 100+ rushing yards [NO]` (ask 0.91, `model_p` 0.91 — zero edge).
  - **Same-player NO correlation:** `Derrick Jones Jr.` (`8+ REB` and `3+ STL`) appeared as a NO leg across **all 7 Wave 4/5 tickets** and missed on all 7.

## 3. Rules & Concrete OOS Fixes to Test

1. **Ban zero-edge market-price filler (`model_p <= side_ask` or `model_p is None`):**
   - Would have eliminated **11/15 (73.3%)** of Wave 4/5 misses (including the sole leg that would have killed all 3 cashed-out tickets!), **7/27 (25.9%)** of morning misses, and **3/3 (100%)** of live misses.
   - **Test OOS:** Require strict `model_p > side_ask + min_edge` (no `live_market_price` or unmodeled filler) on all bot-constructed tickets (Dec 26+ slates).
2. **Enforce max 1 prop per player per ticket (both YES and NO) and cap cross-ticket player concentration:**
   - Stacking 2–4 correlated YES props on OKC bench players (`Stirtz`, `Williams`) destroyed Wave 3; reusing `Giannis 8+ REB` killed 10/12 morning tickets; reusing `Derrick Jones Jr.` hit 7/7 Wave 4/5 tickets.
   - **Test OOS:** Cap at **<= 1 prop per player per ticket** and **<= 30% of tickets in a wave** sharing any single player. (Note: Dec 26 morning wave already achieved 0 same-player YES stacking and 0 `YES_PROT` legs.)
3. **Preserve early cash-out monitoring on deep late-stage combos:**
   - Selling at 37.6–46.3c with 35–36 legs hit and 10–14 open converted 3 settlement losses into **+$530.80** realized profit (+$283.49 bot-only). Formalize EV-based cash-out thresholds (compare live bid net of exit fee vs remaining-legs model product).
4. **Enforce the 0.85 `fill/fair` floor on high-multiple combos (no override below 0.70):**
   - 20/25 Dec 25 fills missed 0.85, giving up $20.20 (43.2% of stake) before any model edge.
