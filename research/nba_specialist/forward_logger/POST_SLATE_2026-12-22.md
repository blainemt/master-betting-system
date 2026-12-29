# Post-slate grading — 2026-12-22 (PT)

Run: `2026-12-23T08:24:04-08:00` PT (`grade_slate.py --date 2026-12-22`, exit 0, `errors: []`, `audit.db_touches: 0`, `kalshi_box_mismatch: 0`).
Paper only — no live bets, no DB access, no git-tracked source edits.

## Slate check & completion status

ESPN scoreboard confirms **3 NBA games** on `2026-12-22` (PT); all 3 are now `STATUS_FINAL` (the earlier Dec 22 9:33 PM PT catch-up graded TOR@WSH and DET@OKC while DAL@GS was still live):

| Event | Matchup | Tip (PT) | Final | Close spread (home) / total | T-5 mins | Starters confirmed | Graded legs | Clean blowout | Clean Q/DTD |
|---|---|---|---|---|---|---|---|---|---|
| 401910169 | TOR@WSH | 4:00 PM | WSH 109 – TOR 102 (tot 211) | +1.5 / 221.5 (DraftKings) | 5.5m | TOR yes, WSH yes | 434 | YES | YES |
| 401910170 | DET@OKC | 5:00 PM | DET 127 – OKC 117 (tot 244) | -1.5 / 217.5 (DraftKings) | 14.3m | DET yes, OKC yes | 490 | YES | YES |
| 401910171 | DAL@GS | 7:30 PM | DAL 128 – GS 118 (tot 246) | +3.5 / 222.5 (DraftKings) | 14.3m | DAL no, GS no (RotoWire expected only; 2 GS mismatches) | 358 | NO | YES |

- Total Dec 22 ladder legs graded: **1,282** (641 hit / 641 miss / 0 DNP / 0 Kalshi-vs-box mismatches).
- DAL@GS added **+358** graded legs and **+1** clean Q/DTD game; clean blowout count stayed unchanged because `starters_confirmed` was `False` for both DAL and GS at last pre-tip capture (GS actual starters swapped Malevy Leons in for Brandon Williams).
- Note on injury data hygiene: DAL's `Sergio Larrea` (NBA official PDF `Available`, 0 min DNP-CD) and `Sergio de Larrea` (RotoWire `Prob`, 0 min) appear as two separate rows in consensus latest (`0` ladder legs affected).

## Injury-listed players: Q/DTD/Doubtful timeline -> outcome (2026-12-22)

Consensus latest breakdown (43 players): **34 OUT (0 played)**, **7 AVAILABLE (7 played)**, **1 AVAILABLE (0 played — Sergio Larrea DNP-CD)**, **1 PROBABLE (0 played — Sergio de Larrea DNP-CD)**.

Players tagged Q/DTD/Doubtful at any pre-tip capture and how they resolved:

| Team | Player | Earlier status (sources) | Latest consensus | Played | Box min |
|---|---|---|---|---|---|
| DAL | Naji Marshall | DTD/Q (espn, nba_pdf, rw) | AVAILABLE | yes | 12.0 (-11.0 vs season 23.0) |
| DAL | Tobi Lawal | Q (nba_pdf) | OUT | no | — |
| DET | John Collins | DTD/Q (espn, nba_pdf, rw) | AVAILABLE | yes | 31.0 |
| GS | De'Anthony Melton | Q (nba_pdf, rw) | OUT | no | 0.0 |
| GS | Gary Payton II | DTD (espn) | AVAILABLE | yes | 13.0 |
| OKC | Jaylin Williams | DTD (espn) | OUT | no | 0.0 |
| TOR | Jakob Poeltl | DTD/Q (espn, nba_pdf, rw) | OUT | no | — |
| WSH | Tre Johnson | DTD/Q (espn, nba_pdf, rw) | AVAILABLE | yes | 13.0 |

Consensus OUT counts drove severe rotation compression across all 3 games: **OKC (8 OUT)**, **GS (7 OUT)**, **DAL (6 OUT)**, **DET (5 OUT)**, **TOR (5 OUT)**, **WSH (3 OUT)**.

## Cumulative paper-only scorecard (Dec 17–22, 2026; gate = 100 clean games)

Updated in `summary.md` / `summary.json` (`2026-12-23T08:24:09-08:00` PT):

- **Final games logged:** 42 (holdout-eligible 42; +1 from Dec 22 catch-up)
- **Clean blowout-minutes games:** **27 / 100** (unchanged)
- **Clean Q/DTD-mixture games:** **28 / 100** (+1)
- **Legs graded:** 11,578 (DNP 202, ungraded 78, Kalshi-vs-box mismatches 4)
- **Empirical play rates (consensus latest):** `AVAILABLE` 38/43 (0.884), `DTD` 0/2 (0.0), `OUT` 0/302 (0.0), `PROBABLE` 0/1 (0.0)

Key cumulative paper-test metrics (all CIs still cross 0; **no actionable edge yet**):

- **(a) Low alt YES (`ask >= .85`, drop `hist_miss_rate >= 15%`, `n_prior >= 5`):**
  - all: n=665 g=28 hit=0.902 ask=0.907 diff=-0.005 CI[-0.037,+0.021] roi=-0.011
  - kept: n=466 g=28 hit=0.923 ask=0.915 diff=+0.007 CI[-0.021,+0.034] roi=+0.002
  - dropped: n=199 g=28 hit=0.854 ask=0.887 diff=-0.033 CI[-0.090,+0.014] roi=-0.045
  - lowalt-threshold subset kept: n=428 g=28 hit=0.932 ask=0.917 diff=+0.015 CI[-0.011,+0.040] roi=+0.011 (dropped: n=175 hit=0.851 ask=0.887 diff=-0.036)
- **(b) 40% empirical blend (`0.6*cal_p + 0.4*(1 - hist_miss_rate)` on low alt YES, n=599 g=28):**
  - `cal_p` Brier 0.0933 / LL 0.3316 vs `blend40` Brier 0.0934 / LL 0.3320 vs `raw` 0.0962 / 0.3446 vs `ask` 0.0939 / 0.3377
  - diff (`blend40 - cal_p`): Brier +0.00008 CI[-0.0034,+0.0030], LL +0.00041 CI[-0.0105,+0.0107] (flat vs `cal_p`)
- **(c) `model_below_ask` filter (drop `cal_p < ask`):**
  - low alt YES kept: n=72 g=26 hit=0.889 ask=0.895 (-0.006) vs dropped: n=529 g=28 hit=0.896 ask=0.903 (-0.007) — no separation
  - NO `ask >= .85` kept: n=233 g=28 hit=0.871 ask=0.888 (-0.017) vs dropped: n=1099 g=28 hit=0.920 ask=0.925 (-0.005)
- **(d) `>15%` prior-miss trap filter (YES & NO):**
  - `yes_ask85` kept: n=467 hit=0.923 (+0.008) vs dropped: n=198 hit=0.854 (-0.034)
  - `yes_ask70_85` kept: n=133 hit=0.789 (-0.002) vs dropped: n=548 hit=0.754 (-0.012)
  - `no_ask85` kept: n=1548 hit=0.937 (-0.003) vs dropped: n=273 hit=0.883 (-0.009)
  - `no_ask70_85` kept: n=271 hit=0.793 (-0.005) vs dropped: n=664 hit=0.774 (+0.007)
- **(e) Full Kalshi ladder calibration (40–60c mid vs 70–95c alt):**
  - YES mid: n=938 g=28 hit=0.498 ask=0.498 (+0.000) roi=-0.033 (`raw` Brier 0.2597 / `cal` 0.2488 / `ask` 0.2485)
  - NO mid: n=968 g=28 hit=0.476 ask=0.501 (-0.025) roi=-0.081 (`raw` Brier 0.2576 / `cal` 0.2467 / `ask` 0.2464)
  - Baseline all alt 70–85c: n=1616 g=28 hit=0.772 ask=0.774 (-0.002) roi=-0.018
  - Baseline all alt 85–95c: n=1553 g=28 hit=0.896 ask=0.897 (-0.001) roi=-0.008
  - `anchors raw_edge_ge10` -> same-ladder alt 85–95c: n=132 g=27 hit=0.909 ask=0.896 (+0.013) CI[-0.039,+0.064] roi=+0.008 (`cal_edge_ge10` remains n=0)
- **(f) 85–95% NO legs with a Q/DTD teammate:** still **n=0** (watch cohort; without: n=965 g=28 hit=0.899 ask=0.904).

### Dec 22 single-slate band snapshot (all 3 games)

- YES mid 40–60: n=100 hit=0.550 ask=0.503 (**+0.047**) | NO mid 40–60: n=98 hit=0.469 ask=0.500 (-0.031)
- YES alt 70–85: n=74 hit=0.811 ask=0.771 (**+0.039**) | YES alt 85–95: n=62 hit=0.968 ask=0.898 (**+0.070**)
- NO alt 70–85: n=98 hit=0.724 ask=0.776 (**-0.051**) | NO alt 85–95: n=124 hit=0.887 ask=0.900 (-0.013)
- Low alt YES >=85 (miss15): kept n=36 hit=0.972 ask=0.923 (+0.049) vs dropped n=32 hit=0.969 ask=0.883 (+0.085)
- `model_below_ask` YES >=85: dropped n=58 hit=0.983 ask=0.901 (+0.082) vs kept n=5 hit=0.800 ask=0.892 (-0.092)
- `NO >=85` (trap15): kept n=199 hit=0.925 ask=0.939 (-0.014) vs dropped n=18 hit=0.833 ask=0.878 (-0.044)
- Zero `|cal_p - ask| > 0.05` legs; 41 alt (`ask >= .70`) legs with `|raw_model_p - ask| >= 0.10` hit 30/41 (73.2%).

## Notable high-rated misses on 2026-12-22 & root causes

Two of three games blew far past closing totals (**DET@OKC 244 vs 217.5, +26.5 pts; DAL@GS 246 vs 222.5, +23.5 pts**) while missing 5–8 rotation players per team. That produced a classic **skeleton-roster tail-inflation regime** where healthy starters and bench fill-ins played +5 to +12 extra minutes and cleared high NO thresholds simultaneously:

1. **Immanuel Quickley (TOR) `PTS 30 NO`** — ask 0.93, cal 0.932, raw 0.943, `h_miss=0.0%` -> **actual 40 PTS** (35m vs 32.5m season). With Kawhi Leonard, Scottie Barnes, and Jakob Poeltl all OUT, Quickley absorbed primary scoring usage and hit a ceiling game. *Signal/rule:* flag NO `PTS` legs on the remaining #1 guard/scorer when 2+ high-usage teammates are OUT (unhedged tail-usage spike).
2. **Brandin Podziemski (GS) `AST 8 NO`** (ask 0.84, cal 0.852, raw **0.928**, +8.8pt raw gap), `PTS 25 NO` (ask 0.85), `3PT 5 NO` (ask 0.85), `AST 6 NO` (raw **0.784** vs ask 0.60, +18.4pt raw gap) -> **actual 29 PTS / 11 AST / 7 3PT** (33m). Curry, Butler, Draymond, Moody, and Melton all OUT turned him into GS's de facto primary ballhandler/creator. *Signal/rule:* raw model badly lagged vacated creation/usage; do not trust NO assist/points alts when >=3 starting-caliber handlers are OUT.
3. **Collin Murray-Boyles (TOR) `REB 10 NO`** (ask 0.76, raw **0.897**, +13.7pt raw gap), `PTS 20 NO` (ask 0.81, raw **0.889**) -> **actual 22 PTS / 11 REB** (**35m** vs 24.0m season, +11.0m). Frontcourt depleted (Poeltl/Barnes/TJD OUT). *Signal/rule:* minutes-expansion alert when >=2 same-position rotation players are OUT and starter status flips up; market repriced him far closer to reality than raw PMF.
4. **Morez Johnson Jr. (DAL) `REB 10 NO`** (ask 0.86, raw 0.900), `PTS 15 NO` (ask 0.81, raw 0.888), `REB 8 NO` (raw 0.773 vs ask 0.66, flagged `trap15`) -> **actual 16 PTS / 13 REB** (**31m starter** vs 18.7m season, +12.3m). Plus **Charles Bassey (GS) `REB 12 NO`** (ask 0.83) -> **13 REB** (**30m** vs 18.2m season, +11.8m), and **Daniel Gafford (DAL) `AST 6 NO`** (ask 0.98, raw 0.974) / `AST 4 NO` (ask 0.86) / `REB 10 NO` (ask 0.81, flagged `trap15`) -> **13 REB / 6 AST** (**33m** vs 24.0m season, +9.0m). *Signal/rule:* cap NO confidence whenever a big is projected >=+6m above season average due to frontcourt injuries.
5. **Other high-ask NO misses already flagged or L5-trending:**
   - **Isaiah Hartenstein (OKC) `PTS 15 NO`** (ask 0.89) -> 19 PTS (34m vs 26.8m season, hit 2 threes vs 0.0 season avg) — **flagged `trap15` (16.7%) + `model_below_ask`**.
   - **Isaiah Joe (DET) `AST 6 NO`** (ask 0.91) -> 8 AST (L5 AST 4.6 vs 2.9 season) — **flagged `trap15` (20.0%) + `model_below_ask`**.
   - **Daniss Jenkins (DET) `3PT 5 NO`** (ask 0.89) -> 5 3PT (36m; L5 3PT 3.8 vs 2.4 season!) — **`model_below_ask`**; L5 hot-streak feature candidate.
   - **Caleb Martin (DAL) `3PT 4 NO`** (ask 0.97) / `PTS 15 NO` (ask 0.93) / `3PT 3 NO` (ask 0.85, flagged `trap15`) -> 16 PTS / 4 3PT (26m). **Gui Santos (GS) `3PT 4 NO`** (ask 0.96) / `3PT 3 NO` (raw 0.893 vs ask 0.83) -> 18 PTS / 4 3PT (27m). **Zaccharie Risacher (DAL) `PTS 20 NO`** (ask 0.92) -> 20 PTS (29m, L5 12.2 vs 9.3 season). **Nique Clifford (OKC) `3PT 2 NO`** (ask 0.86) -> 2 3PT (20m vs 12.2m season). **Aday Mara (OKC) `AST 6 NO`** (ask 0.98) / `AST 4 NO` (ask 0.86) -> 6 AST (30m vs 23.7m season). **Anthony Davis (WSH) `REB 16 NO`** (ask 0.88) -> 16 REB (L5 13.2 vs 11.1 season).
6. **Notable high-ask YES misses:**
   - **RJ Barrett (TOR) `PTS 15 YES`** (ask 0.89, cal 0.859, raw 0.654) -> 9 PTS (33m, cold shooting) — **already avoided by all 3 filters** (`miss15` 17.6%, `trap15`, `model_below_ask`).
   - **Allen Graves (TOR) `PTS 5 YES`** (ask 0.84, raw 0.739) -> 2 PTS (24m) — **already avoided by `trap15` (50.0%!) + `model_below_ask`**.
   - **Yaxel Lendeborg (GS) `PTS 15 YES`** (ask 0.80, raw 0.612) -> 13 PTS (33m) — **already avoided by `trap15` (30.8%) + `model_below_ask`**.
   - **Naji Marshall (DAL) `REB 2 YES`** (ask 0.76) -> 0 REB (**12m return from Q/DTD vs 23.0m season!**) — **already avoided by `trap15` (40.9%)**, and confirms the value of a minutes-restriction flag on first-game-back Q/DTD players.
   - **Caleb Martin (DAL) `REB 2 YES`** (ask 0.86, cal 0.861, raw 0.869) -> 1 REB (26m) — clean low-count variance miss (no filter fired).

### Takeaway for next feature experiments (paper OOS only, not promoted)

- **Vacated-minutes / skeleton-roster NO-side guard:** Dec 22's single-slate split (YES alt 85–95c **96.8%** vs NO alt 70–85c **72.4%**, NO alt 85–95c **88.7%**) shows our biggest remaining tail risk on high-ask NO legs is **heavy-OUT teams (>=4–5 rotation players OUT)** expanding surviving players' minutes by +5 to +12m and inflating game pace. Candidate paper feature to test OOS once at ~100 clean games: tag `is_depleted_team` (`team_out_count >= 4` or projected `min_delta >= +5`) and track NO vs YES calibration separately in that slice.
- **L5 trend gap on 3PT/AST/REB NO legs:** Daniss Jenkins (3.8 vs 2.4 3PT), Isaiah Joe (4.6 vs 2.9 AST), Anthony Davis (13.2 vs 11.1 REB), and Risacher (12.2 vs 9.3 PTS) all spiked right after L5 surged ahead of season mean.
- **Existing `>15%` prior-miss filter** kept working cleanly on YES misses on Dec 22 (caught RJ Barrett, Allen Graves, Yaxel Lendeborg, Naji Marshall) and on NO misses (caught Hartenstein, Isaiah Joe, Caleb Martin 3PT 3, Gafford REB 10), even though the small 3-game YES >=85c sample happened to hit 96.9% on dropped legs.

## Next gate status

- Continue daily pre-tip logging + post-slate grading toward **100 clean blowout / 100 clean Q/DTD** games (currently **27 / 100** and **28 / 100**).
- Alert threshold NOT reached (no verified actionable edge, not at 100-game milestone, no pipeline bug). Staying silent to Grok Bot and Chief of Staff per standing instruction.
