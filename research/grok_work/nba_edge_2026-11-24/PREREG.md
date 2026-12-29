# NBA edge push — preregistration (written Nov 24, 2026 ~4:27 PM PT, BEFORE any outcome in these datasets was looked at)

Owner request (Blaine, Nov 24 4:21 PM PT): "I feel like it'd be great to crack the nba." + "find every potential edge possible" + "stay organized and accurate".
Paper research only. Never places bets. Nothing here changes promotion rules; a survivor only becomes a forward SHADOW test.

## 1. Data (read-only sources)
- **A = paper legs**: `research/mass_search/data/k_legs.parquet`, league nba (36,545 Kalshi prop legs, Nov 6–23, both YES and NO sides, ask ≤ 0.90, model_p frozen pregame, Kalshi settlement grades).
- **B = Kalshi NBA ladders**: `snapshots.db.kalshi_ladder_snapshot` league nba (1.82M snapshots, Oct 21–Nov 24; series PTS/REB/AST/3PT/PRA/SPREAD/TOTAL). Settled via Kalshi public read-only GET /markets (same source as `_grade_day.py`). Decision snapshot = LAST snapshot fetched ≥15 min before tip (and ≤ 8 h before). Entry price = that snapshot's ask on the chosen side (yes_ask or no_ask), dropped if ask ∉ [0.02, 0.98] or ask missing. Each (ticker, side) is one bet.
- **News/injuries**: `snapshots.db.news_event` (nba injury_status transitions, first_seen_at), `injury_snapshot`.
- **Books**: `snapshots.db.line_snapshot` Pinnacle / FanDuel / Bovada NBA (Oct 21–Nov 24); last quote ≥15 min before tip; two-way no-vig.
- Schedule/scores: `master.db.events`.

## 2. Chronological splits (by game date, PT) — fixed now
- DISCOVERY: games ≤ 2026-11-15
- VALIDATION: 2026-11-16 … 2026-11-19
- SEALED HOLDOUT: 2026-11-20 … 2026-11-23 (opened only for cells that pass discovery BH AND validation; reported once).
- Nov 24 games (not settled) excluded.
For A (starts Nov 6) the same cut dates apply.

## 3. P&L, fees, clustering
- Per contract, taker at the real ask: fee = ceil(0.07·P·(1−P)·100)/100. Win pnl = 1 − P − fee; loss = −P − fee. ROI = Σpnl / Σ(P+fee).
- Inference clusters by GAME (all rungs/sides/players in one game = one cluster). One-sided t-test on game-cluster mean pnl (sum pnl per game / sum cost per game, weighted). 90% CIs by game-cluster bootstrap (2,000 reps).
- Sensitivity: +1¢ slippage reported for every passer.

## 4. Multiple testing (ONE family)
- Every cell tested (all mechanisms, all human/market-factor extras, BOTH directions/sides) is enumerated in `cells_tested.csv` and goes into ONE Benjamini–Hochberg family at q = 0.10 on DISCOVERY p-values. Calibration blend tests are reported separately (they are model comparisons, not bet cells) with their own p-values.
- Cell minimum: ≥ 30 games and ≥ 100 bets in discovery, else not tested (logged as "skipped_small").
- **Pass rule**: BH q ≤ 0.10 on discovery AND validation ROI > 0 with one-sided cluster p < 0.05 AND (≥ 15 games in validation) AND holdout ROI > 0. Robustness check reported, not gating: ROI at +1¢.
- Passing → forward SHADOW test only (no real money); promotion later only via the existing OOS rule (LEDGER / mass_search PREREG).

## 5. Calibration (task 2)
On A (props, model_p available): fit on DISCOVERY, evaluate on VALIDATION+HOLDOUT:
- K: Kalshi ask as probability (side-specific); K_mid: mid (from yes/no asks when available via B join; else ask).
- M_raw: model_p. M_iso: isotonic(model_p). M_shrink: logistic(a + b·logit(model_p)).
- BLEND: logistic(a + b·logit(ask) + c·(logit(model_p) − logit(ask))) — "market-anchored". Model weight survives iff c > 0 with 95% game-cluster bootstrap CI excluding 0 on VALIDATION+HOLDOUT refit check, AND OOS Brier/logloss of BLEND < K (paired game-cluster bootstrap p < 0.05).
- Also: OOS ROI of betting BLEND edges (blend_p − ask − fee > 0.02) — enters the BH family as cell `calib:blend_edge>2c`.

## 6. Mechanism cells (each crossed with side ∈ {YES, NO} and, for props, direction where meaningful)
(a) late news vs stale quote: player's TEAMMATE first_seen OUT/doubtful within 120 min before decision snapshot and the player's Kalshi ladder unchanged (yes_ask identical) since before the news → YES (overs) / NO; player HIMSELF moved to questionable/out → NO.
(b) teammate-out usage: n teammates listed OUT at decision time (0 / ≥1 / ≥2) × family.
(c) rest/travel: team back-to-back, opponent back-to-back, rest advantage (+/−), 3-games-in-4-nights.
(d) favorite–longshot by rung: side ask bands [0.02,.10),[.10,.20),[.20,.35),[.35,.50),[.50,.65),[.65,.80),[.80,.90),[.90,.98] × {props, spread, total}. Explicit test: NO side when YES ask ∈ [0.80,0.97] for spread/total (the 80.7% vs 86.9% follow-up) and for props.
(e) sharp-book gap: Pinnacle (fallback FanDuel) no-vig p for the same player/stat/line (Kalshi threshold k ↔ book line k−0.5) minus Kalshi ask: bands ≥ +3¢, ≥ +6¢, ≤ −3¢, × side.
(f) price movement into tip: Δ = decision ask − ask at first snapshot ≥ 3 h before tip; cells: steamed (Δ ≥ +3¢), drifted (Δ ≤ −3¢), flat; × side (follow vs fade).

## 7. Extra hypotheses (Blaine's "find every edge" — human + market factors), same BH family, both directions
Human: fatigue (b2b, 3-in-4, road b2b); motivation (team on ≥3-game losing streak / winning streak); revenge (lost to this opponent earlier this season); rivalry (same division); milestone chasing (round-number points rungs 20/25/30/40 — tested both ways); coach rotation / minutes (proj_min < 24 bench vs ≥ 34 heavy); garbage time / blowouts (game spread |line| ≥ 10 from ladder mid, star props overs/unders); pace (game total ≥ 235 vs ≤ 222; overs/unders on props).
Market: stale quotes (quote_age ≥ 45 min); public-team bias (LAL, GSW, BOS, NYK, PHI YES vs NO); star public bias (player's points main line ≥ 25 → overs YES vs NO); round-number lines (threshold ∈ {10,15,20,25,30,35,40} vs not); recency overreaction (player hit the same rung last game / missed it → this game); thin book (ask size small vs large); rung position (softest rung vs deeper alts). Combo-vs-single pricing: no combo price history captured → logged as UNTESTABLE (data gap), not silently dropped.
Refs: no referee data captured → UNTESTABLE.

## 8. Outputs
`RESULTS.md`, `cells_tested.csv` (every cell: split stats, p, q, pass flags), `calibration.json`, scripts. Small files only (disk tight). Commit locally; never push.

## Amendment 1 (Nov 24 ~4:40 PM PT, before any outcome looked at; only feature-availability checks done on a dry run with dummy results)
- Data B split sizes: DISC 138 games, VAL 19, HOLD 32. Validation min games lowered from 15 → 10 for cells (VAL only has 19 games).
- (b) teammate-out: the NBA PDF lists ~4–5 OUT per team almost every night (two-way/long-term), so raw count is uninformative. Replaced by
  `n_out_sig` = OUT teammates who had a Kalshi points ladder in any EARLIER game (rotation players); cells 0 / ≥1 / ≥2.
- (e) book gap uses Pinnacle, FanDuel fallback (exact-line match only; coverage is low, ~4–10% of prop rows).
- Recency: `prev_hit` = same player/stat/rung result in his previous game (1/0).
