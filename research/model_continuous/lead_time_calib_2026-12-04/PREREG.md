# PREREG: lead-time calibration of the frozen #187 group-Platt NB floor p (written Fri Dec 4 2026 ~04:30 PT, before any outcome is joined)
Paper only. Read-only on live DBs (mode=ro). No live-code change. Requested via Grok Bot / Blaine for Web Research Scout #190.

## 0. Question and hypothesis
All alt-floor haircuts (#182-#189) were measured on lines snapshotted ~10 min before tip. Do legs priced EARLY (T-2h or more before tip) miss the frozen calibration by more?
H1 (confirmatory): gap(early) - gap(near-close) <= -1.0 pp, 95% game-clustered CI upper bound < 0, on >= 150 games, where gap = mean(y - p_cal) over legs with p_cal >= 0.80.
(Negative = early legs are worse, i.e. more overconfident.)

## 1. Data (already stored; NO Odds API pull: ODDS_API_KEY returns DEACTIVATED_KEY, checked 2026-12-04 04:12 PT)
Inventory facts known before scoring: quotes_nba.pkl / odds_hist.db have 1 snapshot per game at ~0.16 h, with ~100 games also snapshotted at T-6h and ~80 at T-12..24h; snapshots.db line_snapshot has scheduled slots T-6h (mean lead 5.6 h), T-2h (1.8 h), T-60m (0.83 h), T-15m (0.17 h), T-3m (0.02 h) for 2026-27 (Oct 21 - Dec 3). No outcome has been looked at.
- Set F (forward, 2026-27, clean out-of-sample for the Platt): data/snapshots.db line_snapshot, league nba, market PROP:player_points, source Pinnacle, scheduled slots only, fetched before tip (lead >= 0). Anchor = Pinnacle two-sided over/under at ONE line for the player in that (event, slot), no-vig p_over = a/(a+b) with American->implied. This is the live kalshi_alt.anchor Pinnacle path. Start time = master.db events.start_utc. (Bovada/FanDuel/Dabble/Underdog are not anchors: ladders or one-sided or pick'em, excluded by the live anchor rule.)
- Set H (historical, odds_hist.db NBA prop_lines, 13 books): modal line per (event, snapshot, player) = line with most books (tie: mean no-vig p closest to .5); p = mean no-vig over; devig on decimal odds. Actuals from data/engine/quotes_nba.pkl via (event_id, player). Season label = pkl season. H-OOS = season 2025 only (the #187 test season; the Platt was fit on 2023-24, so 2023/2024 games are in-sample and are reported only as descriptive).
- Actuals: F from ESPN box JSON (data/raw/grading/espn_nba_*.json, plus box_cache/ here for missing games fetched from the public ESPN summary endpoint) through models.grade_evidence.statistic(PTS) and explicit_dnp; completed games only. Player not found in box = excluded (counted). Explicit DNP = excluded in the primary, counted as a loss in sensitivity S3.

## 2. Leg construction (identical to scout187b legs())
r = dispersion from models/lab/artifacts/kalshi_alt_dispersion.json bucket nba|PROP:player_points|<main//10*10>:<+10> ; mu solved so NB_sf(floor(main)+1) = p_over_nv; for offset 1..12: thr = floor(main)+1-offset >= 1, pm = NB_sf(thr; mu, r); keep 0.5 < pm < 0.999; y = actual >= thr.
Frozen Platt on z = logit(pm): role (main < 15): a=0.132, b=0.780; star (main >= 15): a=0.017, b=0.917. p_cal = sigmoid(a+b z). Selected legs: p_cal >= 0.80. (Sensitivity S1: select and score on raw pm >= 0.80.)

## 3. Lead buckets
Near-close baseline NC: F = slot T-15m (lead 0.02-0.24 h; T-3m only if T-15m absent for that game); H = snapshot with lead <= 0.30 h.
Early buckets: F: T-6h (HIGH), T-2h (MID), T-60m (late-ish; nearest stored proxy for the requested "T-30m", actual lead ~0.8 h); H: lead in (1.5, 8] h and (8, 30] h.
Pooled EARLY (primary) = F{T-6h, T-2h} plus H{lead > 1.5 h}; T-60m is not part of EARLY.

## 4. Primary analysis (the only confirmatory test)
Population: games (F: 2026-27; H: season 2025 only) that have BOTH >= 1 early snapshot (lead > 1.5 h) and a near-close snapshot, and at least one selected leg (p_cal >= .80) in each. Pooled across F and H25, cluster = game. Paired game bootstrap: resample games with replacement, recompute gap_early and gap_NC (each = sum(y-p)/n legs over the resampled games' legs; a game's early legs = all its early-snapshot selected legs from every early slot), diff = gap_early - gap_NC. B=2000, np.random.default_rng(20261203), one stream, analyses consumed in the order of section 7; 95% = percentile [2.5, 97.5].
Verdicts (fixed now):
- SUPPORTED: games >= 150 AND diff <= -0.010 AND CI upper < 0.
- REJECTED: games >= 150 AND CI lower bound > -0.010 (early is not >= 1 pp worse).
- INCONCLUSIVE otherwise; also INCONCLUSIVE/UNDERPOWERED if games < 150.
Also report the minimum detectable difference (approx 2.8 x bootstrap SE).

## 5. Secondary / descriptive (not confirmatory; Holm over the 3 per-slot contrasts reported; all other cells descriptive)
a) Per-lead table (gap, 95% CI, n legs, n games, mean p, hit): F T-6h, T-2h, T-60m, T-15m(NC), T-3m; H25 lead bins; H24 in-sample descriptive.
b) Same-game contrasts vs NC for each early bucket separately (Holm, 3 contrasts: F T-6h, F T-2h, F T-60m), F only.
c) F-only and H25-only primary contrast, role/star split, p_cal band split (.80-.90, >=.90).
d) Mechanism check: on player-lines present at both early and NC, mean(p_early) - mean(p_NC) (does line movement change p) and the share of legs that cross the .80 gate.
e) Unmatched design (all games with an early bucket vs all NC games), sensitivity S2.
f) DNP / unmatched-name rates by lead bucket; sensitivity S3 (explicit DNP as loss).
g) Tip-hour mix by bucket (late-tip confound noted in #190).

## 6. Counterarguments stated up front
- Efficient early lines are calibrated unconditionally; a lead effect would have to come from noisier mu (winner's curse at the p >= .80 gate), late injury/lineup news (outcome-relevant but invisible at entry), or minutes/blowout risk that is priced later. The first is testable here; the second shows up only via DNP/low-minute rate.
- F is Pinnacle-anchored, the Platt was fit on a 13-book consensus mean; F near-close may sit off 0 for that reason, but the contrast cancels this level shift.
- F has ~130-140 games with a T-15m snapshot (T-15m coverage ~55% of games), H25 adds ~55. Power is modest: a 1 pp effect may be undetectable; a miss is not evidence of no effect.
- Early-season (Oct 21 - Dec 3) only; known Oct-Dec phase effects (#188) apply equally to all buckets.
- Starts are mixed across tip hours; slot-to-tip hour mix differs by bucket and is reported.
- Legs inside a player-game are strongly correlated; hence the game-clustered bootstrap.

## 7. Order of RNG consumption in score.py
(1) primary pooled F+H25; (2) F-only; (3) H25-only; (4) per-bucket F T-6h, T-2h, T-60m vs NC; (5) role, star pooled contrasts; (6) per-lead gap CIs in the order of the table; (7) unmatched S2.
