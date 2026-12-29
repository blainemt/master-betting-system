# Dec 8 settled real-Kalshi legs: exposed scoring by family (CURRENT 19)

Model Researcher, Tue Dec 8 2026, ~9:45 PM PT. Paper only. **Exposed, not held-out OOS.** This is a one-night diagnostic of the legs on the 13 settled Dec 8 tickets (lost $18.54). Nothing is promoted here.

## Data and definitions
- **Legs:** the 13 settled Dec 8 tickets BAa, BBa, BCb, BFa, BGa, CBa, CCa, DAa, HAa, QBa, FX1, FX2, FX3, from `research/live_snipe/dec08_hp/placed_<TAG>.json` (525 leg instances). FW1–FW3 are still open and are excluded.
- **Dedupe:** by (ticker, side, context). Context is `live` when the leg's `p_source` is `live_ingame`, otherwise `pregame`. Four spread-NO legs were bought both pregame and live, at different prices and with different information, so they get two rows. That gives **340 rows = 336 distinct ticker-sides**. `n_tickets` counts the tickets that carried the leg.
- **Outcomes:** public Kalshi `/markets` results, fetched Dec 8 about 9:25 PM PT (`kalshi_results_dec08.json`). y = 1 when the Kalshi result equals our side. **284 rows (280 distinct ticker-sides) are finalized and scored.** 56 rows are not scored: 52 are still active (SEA@SJ and SA@MEM late games, on FX1–FX3), 3 are inactive, and 1 is a cancelled scalar (Martone 2+ points, CCa).
- **Ask:** the side ask recorded at build/fill. When tickets recorded different asks, `ask_mean` is their mean and `ask_list` shows each one.
- **model_p:** the side model probability recorded on the leg. **p_cal / cal_use:** the recorded calibrated and policy values. Live legs and market_fallback legs have no model p.
- **Families:** live legs go to live families first.
  - Pregame NCAAB total YES → *NCAAB total over*.
  - Pregame NCAAB spread NO → split by the book spread of the named team: *favorite-by-X NO* or *dog/pick-by-X NO*. Grok Bot's "favorite-margin NO" examples included Hofstra and Evansville, which were **book dogs** (+4.5, +3.5), so both splits are shown.
  - Pregame NCAAB ML, spread YES and total NO → *NCAAB other*.
  - NHL points; NBA model legs; NHL goals/assists market_fallback → *other* (none finalized yet).
- **Fee-adjusted return** = y − ask − 0.07·ask·(1−ask), per $1 contract.
- **CIs:** game-clustered bootstrap, 2,000 draws, seed 20261203. Games are keyed by the event part of the ticker. No CI is shown when there are fewer than 3 games.

## Per-family results (finalized legs only)
| family | n legs | games | hits | hit | mean ask | hit−ask [CI] | fee-adj ret [CI] | n w/ model | mean model_p | hit−model_p [CI] | Brier model_p−ask [CI] | n w/ p_cal | mean p_cal | hit−p_cal | Brier p_cal−ask [CI] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB total over | 75 | 40 | 49 | 0.653 | 0.847 | -0.193 [-0.356, -0.036] | -0.202 [-0.355, -0.046] | 75 | 0.863 | -0.210 [-0.377, -0.045] | +0.0146 [-0.003, +0.034] | 75 | 0.869 | -0.216 | +0.0205 [-0.003, +0.045] |
| NCAAB favorite-by-X NO | 37 | 26 | 34 | 0.919 | 0.890 | +0.029 [-0.067, +0.105] | +0.022 [-0.075, +0.097] | 35 | 0.924 | -0.009 [-0.118, +0.076] | +0.0014 [-0.011, +0.019] | 35 | 0.868 | +0.047 | +0.0056 [-0.008, +0.017] |
| NCAAB dog/pick-by-X NO | 23 | 16 | 20 | 0.870 | 0.896 | -0.026 [-0.137, +0.080] | -0.032 [-0.142, +0.076] | 22 | 0.917 | -0.053 [-0.178, +0.077] | +0.0151 [-0.000, +0.032] | 22 | 0.867 | -0.004 | +0.0079 [+0.001, +0.014] |
| NCAAB other | 25 | 19 | 24 | 0.960 | 0.873 | +0.087 [+0.022, +0.128] | +0.079 [+0.015, +0.119] | 19 | 0.893 | +0.054 [-0.027, +0.104] | -0.0027 [-0.013, +0.013] | 19 | 0.833 | +0.114 | +0.0091 [+0.002, +0.018] |
| live_ingame margin/total NO | 48 | 27 | 45 | 0.938 | 0.910 | +0.027 [-0.040, +0.085] | +0.022 [-0.056, +0.082] |  |  |   |   |  |  |  |   |
| live_ingame other | 9 | 9 | 9 | 1.000 | 0.919 | +0.081 [+0.058, +0.107] | +0.076 [+0.055, +0.099] |  |  |   |   |  |  |  |   |
| NHL points | 51 | 9 | 41 | 0.804 | 0.811 | -0.008 [-0.123, +0.099] | -0.018 [-0.138, +0.095] | 51 | 0.849 | -0.045 [-0.170, +0.064] | +0.0044 [-0.009, +0.018] | 51 | 0.809 | -0.005 | +0.0038 [-0.005, +0.013] |
| NBA | 16 | 2 | 15 | 0.938 | 0.914 | +0.024  | +0.018  | 16 | 0.890 | +0.047  | -0.0007  | 15 | 0.837 | +0.096 | +0.0096  |
| other | 0 |
| NCAAB all team-by-X NO (fav+dog) | 60 | 39 | 54 | 0.900 | 0.892 | +0.008 [-0.065, +0.069] | +0.001 [-0.077, +0.066] | 57 | 0.921 | -0.026 [-0.109, +0.045] | +0.0067 [-0.004, +0.019] | 57 | 0.868 | +0.027 | +0.0065 [-0.002, +0.014] |
| ALL live_ingame | 57 | 27 | 54 | 0.947 | 0.912 | +0.036 [-0.025, +0.086] | +0.030 [-0.028, +0.081] |  |  |   |   |  |  |  |   |
| ALL finalized Dec 8 legs | 284 | 53 | 237 | 0.835 | 0.869 | -0.035 [-0.087, +0.011] | -0.042 [-0.095, +0.005] | 218 | 0.880 | -0.081 [-0.153, -0.017] | +0.0075 [-0.000, +0.017] | 217 | 0.849 | -0.052 | +0.0112 [+0.003, +0.021] |

Instance-weighted view (a leg counts once per ticket; "ticket-kills" = missed leg-instances): NCAAB total over 136 instances / 43 kills; favorite-by-X NO 74 / 7; dog-by-X NO 40 / 3; NCAAB other 43 / 1; live margin/total NO 68 / 4; live other 10 / 0; NHL points 54 / 12; NBA 16 / 1. Total 71 missed leg-instances across the 13 tickets.

Per-ticket finalized / missed legs:
- BAa 23/8 (5 NHL points NO)
- BBa 39/4
- BCb 47/8
- BFa 28/7
- BGa 54/6
- CBa 39/6
- CCa 41/7
- DAa 33/7
- HAa 21/5 (1 NBA, 4 NHL points)
- QBa 22/9 (8 NCAAB overs)
- FX1 43/2 (live: CHI@PIT under 7.5, Arkansas 26+ NO)
- FX2 27/1 (live DePaul 21+ NO)
- FX3 24/1 (live DePaul 21+ NO)

Several of these misses were not in the R&G settlement rows because those rows were graded while many legs were still unfinalized. Examples: the NHL points NO misses on BAa/HAa, and the live Arkansas 26+ NO on FX1.

## Reading the table (counterarguments first)
1. **NCAAB total over is the one clear failure, and the ask was wrong too.** Hit 0.653 vs mean ask 0.847 vs model_p 0.863 / p_cal 0.869.
   - hit − ask = −0.193 [−0.356, −0.036].
   - hit − model_p = −0.210.
   - The model was not uniquely bad here.
   - Across the 40 games with a placed over, final minus the book total averaged **−5.7** points (median −6; 65% of games finished under the book total).
   - In `data/cbb` history (327 slates with 20+ games), only 8 slates (2.4%) were that low against the close.
   - So part of this is a low-scoring slate. It is still a selection failure: deep alt overs carried .90+ asks and p_cal .93–.99.
   - By ask band: ask<.75 n=9 hit .444; .75–.825 n=21 hit .571; .825–.90 n=15 hit .733; ≥.90 n=30 hit .733 (ask .924).
2. **NCAAB favorite-by-X NO did fine** (hit .919 vs ask .890). The three misses: Wake Forest 42+ NO (Wake won by 42, 3 tickets), Syracuse 23+ NO (by 24, 2 tickets), Delaware St. 13+ NO (by 17, 2 tickets; Delaware St. was only a 1.5-point book favorite).
   - The dog-by-X NO split hit .870 vs ask .896: Evansville 6+ NO (by 9), Hofstra 7+ NO (by 10), Green Bay 6+ NO (by 10).
   - Both CIs cross 0. No evidence that these legs are systematically overpriced by the model. p_cal (0.868) was below the hit rate for favorites.
3. **Live in-game legs: no model at all** (see below). 57 finalized, hit .947 vs ask .912, CI crosses 0. 3 misses.
4. **NHL points NO:** hit .804 vs ask .811 vs model_p .849. The raw model is about 4.5pp high; p_cal .809 matches. 10 distinct misses, 12 ticket-kills. CI crosses 0.
5. **NBA:** 16 legs, 2 games (BOS@ATL mostly), no CI. 1 miss: Paul George 10+ YES (9 points).

## CBB market-anchor (MR-40) on the pregame NCAAB legs
Method: `research/cbb/market_anchor.py`, line = the DraftKings book line recorded on the placed leg (cbbpool fallback). The live `market_anchor.apply` instead prefers a Kalshi-implied line from the pool's ladder mids, and the dec08 cbbpool (16:57) includes in-game prices, so I did not use it.

On the Dec 8 legs that MR-40's panel also scored, the book-line anchor differs from that panel's Kalshi-implied p_f by 1.1pp on average (max 4.1pp). Treat anchor values as ±1–2pp.

Anchored cal_use = min(ask, min(p_cal, p_anchor)) − 0.02. Floor test: cal_use ≥ .80 AND ask ≥ .825.

| family | n | hit | ask | p_cal | raw anchor | p_cal after anchor | Brier p_cal | Brier anchored | Brier ask | already below floor | DROPPED by anchor | kept |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB total over | 75 | .653 | .847 | .869 | .827 | .823 | .2748 | .2481 | .2543 | 30 | **4** (1 miss, 3 hits) | 41 |
| NCAAB favorite-by-X NO | 35 | .914 | .886 | .868 | .901 | .851 | .0847 | .0834 | .0792 | 11 | 0 | 24 |
| NCAAB dog/pick-by-X NO | 22 | .864 | .893 | .867 | .886 | .857 | .1024 | .0996 | .0945 | 5 | 0 | 17 |
| NCAAB other (spread YES / total NO) | 13 | .923 | .861 | .823 | .880 | .820 | .0497 | .0467 | .0343 | 6 | 0 | 7 |

Named legs (anchor value → anchored cal_use → floor verdict):
- **Bucknell@UMBC overs 119.5/120.5/122.5** (final 100): anchor .925/.916/.896. cal_use stays .90/.88/.86 because the ask (.92/.90/.88) binds. **Kept.**
- Bethune-Cookman@Virginia over 141.5 (112): anchor .769, already below floor (ask .78).
- Syracuse 23+ NO (24): anchor .810, already below (ask .80).
- Hofstra 7+ NO (10): anchor .832 → .812, kept.
- Evansville 6+ NO (9): anchor .782, already below (ask .77).
- Delaware St. 13+ NO (17): anchor .831 → .811, kept.
- Wake Forest 42+ NO (42): anchor .946, kept.

**Conclusion:** the .80/.825 floor applied to the anchored cal_use would not have removed any of the big NCAAB misses, because their asks were .86–.94. The anchor improves Brier vs p_cal on overs (.2748 → .2481) but lands about at the ask (.2543). On Dec 8 the anchor changes selection only at the margin: 4 legs dropped, 3 of them hits. Moderate confidence.

Post-hoc, not tested: a veto when the anchored p is below the ask by more than 2pp removed 36% of pregame NCAAB misses and 28% of hits (survivors .794). A veto when model_p − ask > .05 removed 42% of misses and 23% of hits (survivors .819 vs .772). All 145 pregame NCAAB total/spread legs hit .772. Both are one-night, after-the-fact looks. They are candidates for a prereg, not rules.

## Live-leg pricing: which code, model or price?
- **FX1** (6:21 PM PT): live legs came from `research/live_snipe/dec08_hp/livepool.py` (6:15 "even live do like 3") → `fw_pool_live.json`. Rule: games in progress, side ask 0.85–0.97, spread ≤ 0.03, live totals only on the under side. **No score/clock cushion and no model** (`pre=None`). The Arkansas 26+ NO was bought in P1 at 11:26 with Arkansas trailing 12–19 (ask .86).
- **FX2/FX3** (~7 PM PT): `livepool3.py` → `fw_pool_live3.json`, placed by pp4.py. It adds a cushion:
  - basketball spread/ML: cushion = 0.45·minutes_left + 6, and spreads only in the second half;
  - totals: need ≥ 1.4·pace + 8;
  - NHL: period-based goal cushions.
  - Still **no probability model**; p is null on every live leg.
- **DePaul 21+ NO** (halftime, Maine 28–23, 20 min left): need = 25.5 points of second-half margin for DePaul. The cushion threshold was 0.45·20 + 6 = 15, so it passed. DePaul won the second half 51–24.
- **CHI@PIT under 7.5** (FX1, PIT 3–0 after P2, ask .93): final 5–3 = 8. No model.

**Is halftime-margin or late-goal variance underpriced? Unknown from Dec 8 alone** (3 live misses). Historical base rates from `data/cbb/games.parquet` halftime scores (25,643 games, 2023–2027) joined to closing spreads:
- Team trailing by 3–7 at half, any pregame line: P(that team outscores the opponent by ≥25.5 in the second half) = 0.48% (n=6,315). Second-half margin sd ≈ 10.3 (2027: 12.4).
- **Pregame favorite by 20+, trailing 3–7 at half** (DePaul-like): P(final margin > 20.5) = **8.0%** (4/50). The DePaul NO asks (.89/.88) imply 11–12%.
- So the price is not obviously rich for the NO. If anything the historical rate is slightly kinder to the NO, but n=50 is small. **Low confidence either way.**
- NHL late-goal variance: NHL pbp on disk is archived to Drive (`data/raw/nhl_pbp/ARCHIVED_TO_DRIVE.md`), so it was not checked.

**Data for a proper test:**
- CBB: halftime and final scores plus closing lines are on disk (above).
- Kalshi in-game asks with timestamps: `research/ncaab/capture/quotes.jsonl` has `observed_at` but no game state. It would need a join to ESPN play-by-play by wallclock, which the Live-Game Model's `clock_model.py` does for NBA.
- `clock_emp_v1` is NBA-only and lost to the ask on its forward sample (Live-Game Model, Dec 8: "do not use clock_emp_v1 for live/alt-line ideas").

**Proposed prereg (not run): LIVE-CBB-HT-1.**
- Universe: CBB games 2024–2026 as train, 2027 season as test. For each game, build the halftime state: margin, pregame closing spread, and the Kalshi spread/total ladder if a quote exists within ±3 min of halftime.
- Model: empirical P(NO on "team wins by over X") by bins of (halftime margin of the named team, pregame spread, X − current margin), shrunk toward a normal second-half model with fitted sd.
- Score: Brier vs the contemporaneous Kalshi live ask, game-clustered bootstrap.
- Pass rule: model beats ask with the CI below 0 on the 2027 test, and the live NO legs at ask ≥ .85 hit at least as often as the ask implies.
- Separately, forward-log every live_ingame leg with score, clock, cushion and ask, so the price-only live rule can be graded on its own.
- Stop: if no timestamped live Kalshi ask can be joined to a halftime state, score the historical base rate only and say so.

## Lessons (which legs missed, why, and the signal)
- **NCAAB overs, 26 distinct misses / 43 ticket-kills.** The slate ran about 6 points under the book totals. Deep alt overs were priced .90+, with model p_cal up to .988.
  - Signal: slate-level total drift is not knowable pregame, but the leg-level gap (model or p_cal above the anchored/market p) flags the model's own overconfidence.
  - The anchor lowers p but the ask-bound cal_use keeps these legs above the floor. A veto on anchored-p < ask is the candidate to prereg.
- **NCAAB team-by-X NO, 6 misses / 10 kills.** Three were book dogs winning outright and covering small margins (Evansville, Hofstra, Green Bay). Upset risk on dog-by-X NO is not in the price: asks .75–.86, model .81–.95.
- **Live, 3 misses / 4 kills.** Price-only selection. FX1 had no cushion; FX2/FX3's cushion (15 points at halftime) is about 1.5 second-half sd.
- **NHL points NO, 10 misses / 12 kills.** Raw model .849 vs hit .804. The calibrated p_cal is fine.

## Files
- `dec08_legs.csv`: 340 rows, one per (ticker, side, context), with tickets, tickets_killed, asks, model_p, p_cal, cal_use, Kalshi status/result/final, book lines, anchor and floor verdict.
- `build_legs.py`, `score.py`, `instances.py`: builders. `family_summary.json`: full numbers with CIs. `kalshi_results_dec08.json`: Kalshi results snapshot (9:25 PM PT).
