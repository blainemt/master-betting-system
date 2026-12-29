# PREREG: 2026-27 holdout test of Web Research Scout #198 (NBA rebounds flat haircut) and #199 (NHL points -3pp) — written Fri Dec 4 2026 (PT), before any holdout outcome is joined or scored
Paper/lab only. No live code, no daemons, DBs opened mode=ro, no Odds API (key 401/deactivated; stored data only). Commit with `git commit --only`, never push.
Sources: research/scout/FINDINGS.md #198/#199, research/web_scout/scout198_reb_line_r.py, scout199_nhl_points_floor.py (+ .out.txt). Loaders/grading reused from research/model_continuous/nba_dud_mixture_2026-12-04 (boxlib.py, mixlib.py, score_reb.py) and lead_time_calib_2026-12-04.

## 0. Disclosure of what I had seen (nothing below is tuned on it)
- MR-31 (nba_dud_mixture, REPORT 91ef93b37) already scored plain NB (artifact r, no haircut) on these same NBA rebounds Pinnacle anchors (off 1..12, pooled, not split by line group): own p>=.80 gap -0.19 pp [-0.98,+0.59], n=7,587. So the prior for A is that the uncut gap is already near zero and a -0.9 pp cut will overshoot (hit-p_cut ≈ +0.7). I expect A to fail its "keep" rule or be unneeded. Stated before scoring so that the rules below are not shaped to the answer. Low/high split, off 1..6 only, played-only (b) and the cut arm are NOT yet scored.
- No NHL points holdout outcome has been joined by me. Scout counts: only 35 NHL points legs at p>=.80 in four seasons; I expect n small.
- Outcomes for NBA scratches (DNP/0 min) and NHL absence were not inspected.

## 1. Data (frozen)
HOLDOUT = 2026-27 only. snapshots.db `line_snapshot`, source **Pinnacle**, scheduled slots T-6h/T-2h/T-60m/T-15m/T-3m, markets NBA PROP:player_rebounds and NHL PROP:player_points, two-sided single line per (event,player,slot), proportional no-vig p = a/(a+b). Per (event,player) the **latest slot with lead >= 0** (smallest lead_h; lead vs master.db events.start_utc). Half-lines only, p in (.02,.98). Pinnacle only: FanDuel is over-only (no no-vig), Bovada has no NHL points rows; Dabble/Underdog are pick'em. This is a declared departure from the scouts' multi-book consensus (quotes_nba/nhl.pkl, 2023-26). NBA events = the 256 MR-31 holdout events (games Oct 21–Dec 3 PT); NHL events = master.db NHL events with start < 2026-12-04 12:00 PT that have a completed ESPN box (data/raw/grading/espn_nhl_*.json). fetch.py pulls features only (no outcomes).
Actuals: ESPN box JSON; NBA REB via boxlib (matched_rows/explicit_dnp, MIN>0). NHL points = G + A from the skater box rows (labels 'G','A'); NHL TOI from 'TOI'.
Kalshi: `kalshi_ladder_snapshot` (NBA PROP:player_rebounds, NHL PROP:player_points), ticker threshold k = floor_strike+.5, price yes_ask.

## 2. Arms and legs
### A. NBA rebounds (scout #198)
- Model: NB(mu, r), r = models/lab/artifacts/kalshi_alt_dispersion.json bucket by 10-unit main line (unchanged, "kalshi_alt artifact r"; 0:10 -> 17.51, 10:20 -> 34.38); mu bisected so P(X > main) = Pinnacle no-vig p.
- Legs: thresholds k = floor(main)+1-off, off = 1..6, k >= 1 (scout's "alts 1-6 below main"; the main-line over itself, off = 0, is excluded as in the scout).
- Arms: UNCUT p; CUT p_c = p - 0.009 flat (scout's rule; not refit on the holdout).
- Universe U for Brier/log loss: legs with uncut p in (.5,.999), identical legs for both arms (cut applied to every leg of U, as the scout did).
- Groups: low = main line < 5; high = main line >= 5 (scout's definition).
- Gap = mean(y - p) over own-selected legs: UNCUT own p >= .80; CUT own p_c >= .80. Also the matched view (legs with uncut p >= .80, scored against p_c).
### B. NHL points (scout #199)
- Model: Poisson(mu), mu bisected so P(X >= floor(main)+1) = no-vig p (artifact r ~ 9.2e5 = Poisson; implemented as Poisson).
- Legs: thresholds k = 1..floor(main)+1 (k >= 1), i.e. line 0.5 -> the main over (k=1); line 1.5 -> the 1+ floor (k=1) and the main over (k=2). All are "points over/floors".
- Arms: UNCUT p; CUT p_c = p - 0.03 on every leg (scout's rule; not refit).
- Selection sets by UNCUT p: S80 = p >= .80; S70 = .70 <= p < .80; S70+ = p >= .70 (pooled). Gap = mean(y - p) and the cut gap = mean(y - p_c) on the same legs (matched view); plus own selection p_c >= .80 and .70 <= p_c < .80.
- Brier/LL universe: all legs with uncut p in (.5,.999) (identical legs, cut on every leg).

## 3. Outcome treatments (both always)
(b) PLAYED-ONLY (decision basis): drop players with explicit DNP / MIN or TOI = 0 / not in a completed box ('nomatch') / no box. (a) SENSITIVITY: explicit DNP or 0 MIN (NBA) or 0:00 TOI (NHL) counted as y = 0 on all legs of that player (assumption: Kalshi settles a scratch as a loss; unverified). For NHL, 'nomatch' (absent from a completed box) is reported separately by count; (a) counts them as losses ONLY if the box lists the team's skaters (a scratch is absent from the box) and the name is not fuzzy-matchable (no player with the same last name and initial) — otherwise excluded. Counts of each status are reported.

## 4. Inference
Game-clustered bootstrap (cluster = game/event_id), B = 2000, seed 20261203, np.random.default_rng, one stream consumed in script order (A, then B; (b) before (a)). Percentile 95% CIs. Two-sided bootstrap p = (2*min(#>=0, #<=0)+1)/(B+1). Holm within each scout's family (b treatment only; (a) descriptive):
- Family A (6): uncut gap low = 0, uncut gap high = 0, cut gap low = 0, cut gap high = 0, ΔBrier (cut - uncut) = 0, ΔLL = 0.
- Family B (8): uncut gap S80, S70, S70+; cut-p gap (matched) S80, S70, S70+; ΔBrier; ΔLL.
Everything else (bands, matched views, Kalshi returns, sensitivity) is descriptive. Look ledger: this is look 1 of both rules on 2026-27; no variants added after scoring.

## 5. Decision rules (point estimates under (b); CI/Holm reported alongside, never used to loosen)
- **A KEEP** iff (CUT low gap and CUT high gap are BOTH within ±0.5 pp) AND ΔBrier < 0 AND ΔLL < 0 (cut beats uncut on U). Else: **UNNEEDED** if UNCUT low and high gaps are both already within ±0.5 pp (scout's own kill rule: nothing to fix; requires >= 150 games per group, else TOO SHORT); else **REJECT/INDETERMINATE** (not within ±0.5 pp or no Brier/LL gain). "CI-supported" additionally needs the relevant Holm p < .05 (for KEEP: ΔBrier and ΔLL). A group with < 150 games is flagged.
- **B KILL** iff the UNCUT gap on S70+ (pooled, played-only) is within ±1 pp (|gap| <= .01), requires n >= 300 legs. If n < 300 legs the result is **TOO SHORT, descriptive only**, no verdict. (If n >= 300 and |gap| > 1 pp the haircut survives the kill test; it is KEPT only if the cut gap is within ±1 pp and ΔBrier < 0.) S80 and S70 reported separately.
- Confidence statements are mine, stated in the REPORT, and account for n/games.

## 6. Kalshi rungs (descriptive; fee-adjusted return = y - ask - 0.07*ask*(1-ask))
Anchor -> ladder snapshot (single fetched_at) nearest to the anchor fetched_at within ±20 min and before tip (as MR-31). Rungs: A k in 1..floor(main)+1 off-rungs per leg definition (off 1..6) and B k in 1..3 (rows present). Selection per arm at the live floor rule: min(p_arm, ask) >= .80 AND .825 <= ask <= .995. Report n, games, hit, mean ask, mean fee-adjusted return with game-clustered CI under (b) and (a) for UNCUT-selected, CUT-selected, uncut-not-cut, ask-only baseline. Return is not a decision input.

## 7. Part C (optional): NBA model p from an issuance BEFORE the ladder snapshot at p >= .80
Search data/predictions, logs, combo receipts (data/real_kalshi_combos.jsonl legs_file, ts_quote/quote_fetched_at), data/leg_prob_sidecar.jsonl for NBA daily_plan issuances with a timestamp earlier than the matching leg's ladder snapshot AND dated before 2026-12-04. If none exist: record "none", stop, no scoring. If they exist: hit - p at p >= .80 split by ladder spread (ask - bid > .05 wide vs <= .02 tight), game-clustered, descriptive only (TOO SHORT if < 3 days).
