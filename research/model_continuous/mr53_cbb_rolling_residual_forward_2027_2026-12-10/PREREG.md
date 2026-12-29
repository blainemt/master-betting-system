# MR-53 PREREG — forward check of the MR-51 rolling night-residual term for CBB totals on live 2027 shadow forecasts (IDEA-342 follow-up)
Written Dec 10 2026 ~8:15 AM PT. Committed BEFORE any 2027 residual (actual − mean_total), score, k fit or night mean is computed. PAPER ONLY, plain python3, no Codex. All inputs read-only; no data/ or live file modified, no promotion, no push.

## Already looked at (schema/coverage only, no outcome quantity)
- forecasts.jsonl (research/cbb_track_2026-11-30/shadow): 13,014 rows, model cbb_track_travel_v1_2026-11-30; non-dry-run rows by pacific_date: Dec 1 675, Dec 2 1,783, Dec 3 870, Dec 4 613, Dec 5 3,327, Dec 6 1,124, Dec 7 591, Dec 8 1,634, Dec 9 1,673, Dec 10 446, Dec 11 141 (many repeated runs per game). Dry-run rows exist for Dec 1–2 only.
- The capture code (shadow_capture.py) writes `mean_total` = the travel-augmented model's total (new_mean_total) and `v2_mean_total` = the older frozen v2 total. The track's model_id is the travel model, so **mean_total is primary**; v2_mean_total is descriptive only (scored with the same frozen coefficients, which were fit on a different series, so it is a mismatch-sensitivity, not a test).
- Scoreboards: 15 ESPN files scoreboard_cbb_20261128…20261212 (the last five fetched 7:57 AM PT Dec 10); event id = game_id. I have not read any score.
- quotes.jsonl has Kalshi total ladders (family `total`, floor_strike, mid, yes_bid/ask, observed_at); there is no sportsbook closing total in the shadow files.
- Prior knowledge that could bias me (disclosed): MR-50 (Dec 9) reported 2027 Dec 1–9 actual − DK close = −1.42 points [−3.05, +0.42] on 2027 games, i.e. the market close ran high in 2027 early December. I have not seen actual − mean_total for 2027.

## Data and selection
- Games: non-dry-run forecast rows with pacific_date in 2026-12-01…2026-12-09. Night = tip date in America/Los_Angeles computed from start_utc (verified against the file's pacific_date; the computed value is used, mismatch count reported).
- One forecast per game: the row with the LATEST observed_at that is strictly before start_utc (ties: later file line). Games with no such row are excluded and counted. Count of games with several eligible rows reported.
- Finals: all scoreboard files loaded, events deduped by id (prefer a completed copy). A game is scored only if status.type.completed is true and both competitor scores parse. actual a = home + away score (includes OT). Not-completed / missing / postponed games excluded and counted. Dec 10+ games excluded.
- Residual e = a − mean_total. Weights wt = 1/sd_total² where fitting is needed (oracle only).

## Definitions reused exactly from MR-51
Night = LA tip date; trailing window = equal-weight-per-game mean of e over the 7 most recent game-nights STRICTLY before night t in the same season; a game-night = a distinct night with ≥1 scored game in this sample; if the prior-7-night window contains <30 scored games, x = 0 (M2) and the term is off (M3, x := s). Feature uses 2027 shadow nights only (Dec 1 onward); earlier 2027 replay forecasts are NOT used for history (they are not live forward forecasts). Normal(mean_arm, sd_total_g) NLL in nats using the forecast's own sd_total for every arm, no sd refit. Normal CRPS secondary.
Arms: M0 = mean_total; M1 = mean_total + s; M2_7 = mean_total + k2_7·x; M3_7 = mean_total + s + k3_7·(x − s) (x:=s when no history).

## Frozen coefficients (no fitting on 2027)
From research/model_continuous/mr51_cbb_rolling_night_residual_2026-12-10/results.json LOSO fits (2025 fit / 2026 fit): s = +0.22243 / −0.70787; k2_7 = 0.70841 / 0.56469; k3_7 = 0.71532 / 0.45730.
PRIMARY = simple average of the two LOSO fits: s = −0.24272, k2_7 = 0.63655, k3_7 = 0.58631 (chosen over a pooled refit because it is exactly what the MR-51 results contain and needs no new fitting). SENSITIVITY: each LOSO fit separately (2025-fit set, 2026-fit set). DESCRIPTIVE ORACLE (in-sample on 2027, labelled, not counted): weighted closed-form k2_7 and s fit on the 2027 games themselves.

## Metrics
Primary: mean per-game NLL improvement of M2_7 vs M0 and of M2_7 vs M1 (positive = M2_7 better), over ALL scored 2027 games (no-history games contribute 0 vs M0 by construction). Also reported restricted to games with history. Secondary: CRPS improvement; mean (a − mean_total) by night with game counts, and the x value used each night; M3_7; arms using v2_mean_total; each LOSO k separately; oracle.
Close arm (descriptive, not in the rule): no sportsbook close exists in the shadow files. Instead a Kalshi-implied median total per game: take non-dry-run `total` quotes, for each ticker the last quote with observed_at < start_utc, mid as P(over floor_strike); linearly interpolate the strike where mid = 0.5 among strikes bracketing 0.5 (needs ≥2 strikes, one mid ≥0.5 and one ≤0.5); Normal(implied median, sd_total) NLL vs M0 and M2_7 on that subset. Labelled a thin-market Kalshi proxy, NOT a book close. If fewer than 100 games qualify it is reported as unavailable. MR-50's DK-based figure above is not recomputed.
CIs: night-clustered bootstrap, resample nights with replacement, B = 2000, seed 20261210, ratio of sums (games-weighted mean), percentile 95%. An independent second implementation (different code path: pandas rolling over nights, scipy norm.logpdf, loop-based bootstrap with the same seed/resampling spec) must reproduce the primary points exactly (|diff| < 1e-9) and CIs to within bootstrap-identical draws; any mismatch is reported.

## Power statement
About 9 nights and ~480 games, with the first night(s) having no history. Night-level shocks are the unit of independence, so the bootstrap CI will be wide relative to MR-51's pooled +0.0046 [+0.0024, +0.0071] (12,592 games, ~300 nights). This is a LOW-POWER sanity check; a pass is weak evidence and a fail is weak evidence too, unless the CI excludes the point in question.

## Decision rule (fixed in advance; point-estimate based, headline on M0 per the request)
- FORWARD SUPPORT: M2_7 − M0 point improvement ≥ +0.001 nats (primary frozen coefficients, all scored games).
- FAIL: that point improvement ≤ 0.
- INCONCLUSIVE: 0 < point < 0.001.
- Qualifier (reported, does not change the label): if SUPPORT but M2_7 − M1 point ≤ 0, call it "SUPPORT vs M0 only: consistent with a pure level shift". If the 95% CI lower bound vs M0 is > 0 the support is called "CI-backed", otherwise "point-only".
- Whatever the label: no promotion follows from this round. A promotion would need a fresh preregistered look on more nights. Confidence will be stated explicitly (expected: low).

## Counterarguments stated up front
1. The live travel model re-fits ratings on 2027 results every run, so forecasts for later nights already absorb earlier misses; this shrinks any rolling-residual gain relative to MR-51's fixed oos_predictions (those may or may not have the same property — MR-51 did not audit it).
2. MR-50 shows the market close in 2027 ran ~1.4 points above actual in Dec 1–9; if the model also overshoots, a persistent early-December level shift (not a night-by-night shock) would favor M1/oracle-type shifts and a rolling term could do well or badly by luck of the path. ~8 usable nights cannot separate drift from shift.
3. 0.001 nats per game is tiny relative to game-level noise; with ~480 games the point estimate will be noisy by an order of magnitude more than the threshold. The ≥0.001 / ≤0 rule is point-based by request and is NOT significance.
4. MR-51 chose the 7-night window and was the best of 6 arms on past seasons, so its past-season gain is selected; the forward check is the only clean test, and it is a single path.
5. Coefficients are LOSO-averaged from two seasons whose own k and s differ a lot (s +0.22 vs −0.71); the 2027 level of s is a guess.
