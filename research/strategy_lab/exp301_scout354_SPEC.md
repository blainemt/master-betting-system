# Exp 301 SPEC: Scout #354 walk-forward on the 80-85% cal_p floor band (exploratory, hash-locked before any run)

Claimed 2026-12-15 10:00 PM PT (exp_claims n=301, owner routine-2026-12-15-2200). Paper only. Read-only on research/forward_tracker/.

## Question
Scout #354 says model-favored legs (cal_p >= 0.80 and cal_p - mid >= 0.03, near tip) hit about 9pp below cal_p and about at the Kalshi mid, mostly CBB. Does that hold in the band legs that only just clear the 80% leg rule (cal_p in [0.80, 0.85)), tested chronologically, and does rating them at min(cal_p, mid + 0.01) improve Brier?

## Data / unit
- Leg set copied from research/web_scout/scout354_sorting_vs_calibration.py: forward_tracker/log.jsonl rows with src == 'live', cal_p present, ticker settled yes/no in results.jsonl (status finalized/settled), last quote with 0 <= lead <= 3 h before tip, one row per leg key, mid = (ask + bid)/2 required. y = 1 if result == side.
- Void/unsettled legs are excluded, never counted as void wins/losses.
- Date = tip[:10]. Cluster = game_id (else event).
- sha256 of results.jsonl and log.jsonl recorded at run time.

## Cells (m = 6)
- C1 PRIMARY: CBB, cal in [0.80,0.85), cal - mid >= 0.03. Statistic mean(y - cal).
- C2: same legs, mean(y - mid).
- C3: all CBB legs with cal in [0.80,0.85): Brier(rule) - Brier(cal), rule = min(cal, mid + 0.01) when cal - mid >= 0.03, else cal. Negative = rule better.
- C4: walk-forward shrink on C1 legs: for test date d, delta_d = mean(y - cal) over C1 legs dated before d (need >= 100 prior legs, else date skipped); p_wf = clip(cal + delta_d, 0.01, 0.99). Statistic Brier(p_wf) - Brier(cal), pooled over test days.
- C5: NBA + NHL, cal in [0.80,0.85), cal - mid >= 0.03: mean(y - cal) (descriptive; expected thin).
- C6: CBB, cal in [0.85,0.90), cal - mid >= 0.03: mean(y - cal) (neighbor band, context).

## Windows
- ALL: every tip date in the leg set.
- WF: chronological walk-forward test dates = sorted dates[3:] (first 3 dates are burn-in only).
- HOLDOUT: tip date >= 2026-12-14 (scout #354's own holdout). Dec 3-13 overlap the scout's discovery sample, so only HOLDOUT is out-of-sample; ALL and WF are in-sample replications and are labelled as such.

## Inference
- 2,000 game-clustered bootstrap resamples (resample games with replacement), seed 301, percentile 95% CI. C1 also gets a Bonferroni CI at alpha 0.05/6 (99.17%).
- Report n legs, n games, n dates per cell per window, and per-date C1 values.

## Decision / kill rule (applies to the #354 down-rating in the 80-85 band)
- KILL if HOLDOUT C1 has n >= 300 legs and mean(y - cal) > -0.02, OR HOLDOUT C3 has n >= 300 and its 95% CI lower bound > 0 (rule hurts).
- CONFIRM (pass to Model Researcher as a feature-work priority, still no live change) if HOLDOUT C1 has n >= 300, >= 7 dates, 95% CI upper < -0.02, and C2 95% CI includes 0.
- Otherwise INCONCLUSIVE: re-run weekly; final call at the first run on/after 2027-01-15 PT whatever n is.
- In-sample windows (ALL/WF) can't confirm or kill; they are reported for direction only.

## Caveat stated up front
pick_log cal_p equals raw model_prob since Nov 30 (calibrator not applied in pick_log). The tracker's cal_p comes from cal_method strings (alt_ladder_v1.leg_prob, cbb_rel:*); the share of rows where cal_p == raw p is reported if a raw p field exists.
