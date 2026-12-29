# NBA edge push — results (Nov 24, 2026, 4:52 PM PT)

Rules: PREREG.md (committed before any outcome was looked at) + Amendment 1 (feature definitions, written before outcomes). Paper only. No orders placed.

## Verdict (plain)
**No NBA edge found.** 218 preregistered cells enumerated (mechanisms a–f + Blaine-style human/market extras, both sides), 177 had enough data to test, **0 passed Benjamini–Hochberg (q ≤ 0.10)** on discovery, so 0 went to validation/holdout gating and **nothing is promoted or registered as a passing shadow test**. Our model adds no information beyond Kalshi's price out of sample.

## Data
- A (paper legs with our model): 36,545 NBA Kalshi prop legs, Nov 6–23, 102 games. DISC ≤ Nov 15 (18,301 legs / 51 games), OOS Nov 16–23 (18,244 / 51).
- B (Kalshi NBA ladders, all series incl. spread/total): 1.82M snapshots → 105,676 (ticker, side) bets at the decision snapshot (last fetch 15–480 min pre-tip), 189 games Oct 21–Nov 23, settled via Kalshi public API (65,231 markets; 2,251 "scalar" settlements dropped). DISC 138 games, VAL 19, HOLD 32.
- Fees: ceil(0.07·P·(1−P)) per contract at the real ask; inference clustered by game.

## 1. Calibration (task 2) — does ANY model weight survive OOS? No.
OOS Nov 16–23, 18,244 legs, 51 games (paired game-cluster bootstrap vs Kalshi ask):

| Predictor | Brier | Log-loss | Brier − Kalshi (90% CI) | p(not better) |
|---|---|---|---|---|
| Kalshi ask | 0.18101 | 0.54078 | — | — |
| Model raw | 0.18720 | 0.57309 | +0.0062 (+0.0036, +0.0089) | 1.00 |
| Model isotonic (fit DISC) | 0.18675 | 0.55535 | +0.0057 (+0.0035, +0.0080) | 1.00 |
| Model logistic shrink (b=0.84) | 0.18769 | 0.56992 | +0.0067 | 1.00 |
| Kalshi recalibrated | 0.18099 | 0.54065 | −0.00002 (−0.0001, +0.0001) | 0.31 |
| **Market-anchored BLEND** | 0.18100 | 0.54069 | −0.00001 (−0.0001, +0.0001) | 0.42 |

- BLEND fit on DISC: logit p = −0.105 + 1.025·logit(ask) **− 0.003**·(logit model − logit ask). Model-residual weight 95% CI (game bootstrap) **−0.126 to +0.148** → indistinguishable from 0. Refit on OOS: +0.083 (−0.020 to +0.204), still not significant.
- BLEND edge bets (blend − ask − fee > 2¢) OOS: **0 bets** — after anchoring, nothing clears the fee.
- Reliability OOS: in every ask band hit < ask (e.g. 85–90¢: hit 83.4% vs ask 87.0%, model 83.2%). On props, Kalshi's **mid** is almost exactly calibrated (OOS YES hit 41.9% vs mid 41.8%; NO 56.5% vs 56.7%), so a taker pays the half-spread + fee and loses ~2–3¢ per contract on average. That is the whole "loss" — there is no forecasting edge to offset it.

## 2. Mechanism + extra cells (one BH family, both sides)
By family (DISC): cells tested / cells with ROI>0 / smallest p / median ROI
| family | cells | ROI>0 | min p | median ROI |
|---|---|---|---|---|
| a | 2.0 | 0.0 | 0.928 | -7.4% |
| b | 16.0 | 0.0 | 0.991 | -7.8% |
| base | 10.0 | 0.0 | 1.000 | -8.1% |
| c | 20.0 | 3.0 | 0.126 | -7.3% |
| calib | 6.0 | 0.0 | 0.892 | -9.1% |
| d | 48.0 | 9.0 | 0.152 | -6.5% |
| e | 1.0 | 0.0 | 0.810 | -4.4% |
| f | 16.0 | 4.0 | 0.122 | -7.3% |
| x | 58.0 | 8.0 | 0.012 | -7.8% |
(a = late news/staleness, b = teammate-out usage, c = rest/travel, d = favorite–longshot by rung, e = sharp-book gap, f = price movement, x = Blaine-style human/market extras, calib = model-gap cells, base = per-series baselines.)

Fifteen smallest discovery p-values (none survive BH; all q = 1.00 after 177 tests):
| cell | DISC bets / games | hit vs ask | DISC ROI | p | q | VAL bets / games | VAL ROI |
|---|---|---|---|---|---|---|---|
| x:quote_unchanged>=120m|spread|yes | 1571 / 125 | 0.270 vs 0.211 | +19.7% | 0.012 | 1.00 | 248 / 19 | -13.5% |
| x:public_team|spread|yes | 854 / 39 | 0.397 vs 0.310 | +21.5% | 0.051 | 1.00 | 119 / 7 | -57.8% |
| x:home|spread|yes | 2370 / 138 | 0.330 vs 0.272 | +14.6% | 0.076 | 1.00 | 351 / 19 | -53.7% |
| f:flat|<1c||spread|yes | 2264 / 124 | 0.243 vs 0.209 | +8.8% | 0.122 | 1.00 | 333 / 19 | -27.5% |
| c:rest_disadv>=1|spread|yes | 881 / 56 | 0.311 vs 0.246 | +19.2% | 0.126 | 1.00 | 164 / 8 | -15.4% |
| d:band[0.65,0.8)|spread|yes | 207 / 67 | 0.778 vs 0.705 | +7.3% | 0.152 | 1.00 | 25 / 8 | -22.5% |
| c:b2b|spread|yes | 559 / 32 | 0.286 vs 0.223 | +20.6% | 0.162 | 1.00 | 155 / 6 | -11.1% |
| d:band[0.5,0.65)|spread|yes | 477 / 135 | 0.625 vs 0.569 | +6.1% | 0.192 | 1.00 | 62 / 17 | -14.7% |
| d:band[0.1,0.2)|spread|yes | 844 / 138 | 0.167 vs 0.140 | +10.2% | 0.218 | 1.00 | 120 / 19 | -5.9% |
| x:win_streak>=3|spread|yes | 895 / 40 | 0.375 vs 0.320 | +11.8% | 0.241 | 1.00 | 145 / 6 | -37.8% |
| f:steam>=+3c|spread|yes | 261 / 39 | 0.502 vs 0.429 | +12.1% | 0.256 | 1.00 | 44 / 6 | -31.0% |
| d:band[0.65,0.8)|total|no | 566 / 138 | 0.765 vs 0.722 | +3.1% | 0.260 | 1.00 | 72 / 19 | +10.4% |
| d:band[0.5,0.65)|total|no | 458 / 138 | 0.614 vs 0.574 | +3.4% | 0.303 | 1.00 | 63 / 19 | +3.9% |
| d:band[0.2,0.35)|spread|yes | 856 / 138 | 0.301 vs 0.270 | +3.8% | 0.314 | 1.00 | 124 / 19 | -28.0% |
| d:band[0.35,0.5)|spread|yes | 796 / 138 | 0.444 vs 0.411 | +2.9% | 0.336 | 1.00 | 116 / 19 | -15.8% |
Pattern: the only positive discovery cells are alt **spread YES** (teams covering) Oct 21–Nov 15, which then flipped hard negative in VAL (Nov 16–19). That is a game-outcome regime swing across ~140 correlated games, not a pricing edge.

### Mechanism-by-mechanism (DISC ROI; VAL ROI)
- **(a) Late injury news vs stale Kalshi quote**: teammate ruled OUT/doubtful ≤120 min before decision while player's ladder unchanged → YES −11.3% (1,592 bets / 35 games), NO −3.5%; VAL −16.4% / +4.4% (3 games). Player's own late downgrade: only 43 bets / 2 games (untestable yet). Kalshi already moves on news or the news is priced elsewhere first.
- **(b) Teammate-out usage**: ≥1 rotation teammate OUT → YES −7.3%, NO −8.6% (16.7k bets / 107 games); every stat series negative both sides. No exploitable redistribution.
- **(c) Rest/travel**: props b2b YES −3.3%, NO −12.3%; opp b2b YES −5.7%; 3-in-4, rest advantage all ≤ 0 on props. Spread b2b YES +20.6% DISC (32 games) → −11.1% VAL.
- **(d) Favorite–longshot / NO on 80–97¢ YES**: props NO when YES 80–97¢: **−40.0%** DISC (4,254 bets / 138 games), −13.2% VAL; YES side −3.0% / −3.8%. Deep alt rungs (≥3 off softest) YES −21%. Longshots (<20¢) lose most. Classic favorite–longshot bias exists, but the high-rung YES side still loses to the spread+fee.
- **Game-line follow-up (the 80.7% vs 86.9% finding)**: on spread+total rungs with YES 80–97¢, YES hit 89.8% vs 89.0% ask in DISC (ROI −0.3%), then **81.1% vs 89.0% in VAL+HOLD** (−10.0%, 90% CI −18% to −3%) — the overpricing replicates *recently*. Buying NO: DISC **−27.2%** (1,012 bets / 138 games, CI −51% to −3%), VAL+HOLD **+33.6%** (381 bets / 51 games, CI −14% to +85%, p = 0.15), pooled **−10.4%** (CI −32% to +14%). Verdict: NO is **not** +EV after fees on the evidence; the recent overpricing is too new and too correlated (51 games) to call. → logged as a forward-only watch (not a pass), see §3.
- **(e) Sharp-book gap** (Pinnacle, FanDuel fallback, exact-line matches): only 3.6% of prop rows match a book line; largest cell 206 bets → book says Kalshi NO is 3¢+ rich: NO −4.4% DISC. Underpowered; needs Kalshi-rung ↔ book alt-line interpolation (data gap).
- **(f) Price movement into tip**: steam ≥+3¢ toward side: props YES −8.3%, NO −13.2%; drift ≤−3¢: YES −6.3%, NO −8.3%. No follow/fade edge.
- **Extras (Blaine-voice)**: losing/winning streaks, revenge (too few), division rivalry, public teams (LAL/GSW/BOS/NYK/PHI), stars, round-number rungs (degenerate: Kalshi PTS/PRA rungs are almost all 5-point steps), recency (hit/missed same rung last game: YES −4.5% / −12.4%), thin/deep book, softest vs deep rungs, home/away, pace (total ≥235 too few / ≤222), blowout spread ≥10 (too few in DISC), bench/heavy minutes, stale quotes. None significant; most negative.
- **Untestable (data gaps, logged not dropped)**: combo vs single-leg pricing (no combo quote history), referees (no ref data), milestone/contract chasing (no contract data; round-number proxy degenerate), coach rotation habits beyond projected minutes.

Discovery had 1/177 cells with p < 0.05 (fewer than the ~9 expected by pure chance, because the taker cost pushes almost every cell negative); 24/177 had ROI > 0 and only 8 of those stayed positive in VAL.

## 3. What goes forward
- **Nothing passed → nothing registered as a passing shadow test; no promotion.**
- **Forward-only watch (NOT a pass)**: NBA game-line NO when YES ask 80–97¢. Frozen rule + grader: `shadow_gameline_no.py` (games from Nov 25 only, last snapshot 15–480 min pre-tip, real no_ask + fee, public settlement). It may only be considered if it reaches ≥30 fresh games with ROI>0 and one-sided game-cluster p<0.05, and even then only via the existing OOS promotion rule.
- New features handed to mass_search / Codex (NEXT_FOCUS.md): Kalshi open→decision movement, quote-unchanged minutes, teammate-OUT (rotation) count, late-news-stale flag, rest/3-in-4/streak/revenge/division, game spread & total from Kalshi ladders, book gap, prev-game rung result. Builder: `build_b.py` (writes b_bets.parquet).
- Most promising untested direction (descriptive only, outside this prereg): props are calibrated at the **mid**, so any NBA edge would have to come from *maker* (limit) fills, not taking the ask. That needs real fill/queue data before it can be tested honestly.

## Files (research/grok_work/nba_edge_2026-11-24/)
PREREG.md · RESULTS.md · cells_tested.csv (every cell, all split stats, p, q) · calibration.json · followups.json · calib.py · build_b.py · tests.py · followups.py · fetch_settle.py · extract_ladder.py · shadow_gameline_no.py. Local data (not committed, small): ladder_nba.parquet 28 MB, b_bets.parquet 2.4 MB, settle_nba.parquet 0.8 MB.
