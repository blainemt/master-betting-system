# PREREG_FORWARD — NCAAB alt-line rest/fatigue (ncaab|alt_line|rest_fatigue)

Written Fri 2026-12-11 about 12:30 AM PT by Grok Bot (paper only; Codex out of usage). Committed BEFORE any forward outcome exists
(forward sample starts 2026-12-12 00:00 PT). No forward scoring was done. A change after commit is a new, separately labelled test.

## Candidate (frozen)
- `frozen_candidate.json` (sha256 `5d0b38f0ed4fec53ff8da57440e9f2ae752967e5b90029145920223d09084060`), produced by `fit.py` on games tipping before 2026-12-11 00:00 PT.
  The scorer must refuse to run if that sha differs.
- Spread legs: shift the model's implied margin for the named team by beta_margin x rest_diff (beta_margin = 0.0367 pts per day of rest edge, rest clipped 1-4 days).
  Total legs: shift the implied total by beta_total x short_count (beta_total = 0.0115 pts per team on 1-day rest). Shift is applied on the normal-quantile
  scale with sigma 11.218 (margin) / 16.547 (total). Exact map in `frozen_candidate.json`.
- Coefficients are EXPLORATORY in-sample estimates with CIs spanning 0; they are frozen as-is (no shrink, no sign flip, no re-fit).

## Forward sample
- NCAAB Kalshi spread (KXNCAAMBSPREAD) and total (KXNCAAMBTOTAL) alt legs in `research/forward_tracker/log.jsonl` (read-only), tip >= 2026-12-12 00:00 PT.
  The as-of capture (`research/codex_manager/builds/2026-12-03_asof_capture`) covers men's college basketball slates but stores no Kalshi asks, so asks come from the tracker.
- A leg = (ticker, side). Use the LAST pre-tip snapshot: logged_at < tip and 0 < ask < 1. Outcomes: `research/forward_tracker/results.jsonl`, binary yes/no only (void/scalar skipped).
- Features: from `data/cbb/games.parquet` schedule fields only, joined on game_id (ESPN event id in the log). Spread named team = ticker suffix letters matched as prefix (away)
  or suffix (home) of the event team code; ambiguous or unmatched => ineligible. Any missing rest feature (opener, team not found) => ineligible, never 0.
  Optional cross-check: team identities and tips in the as-of capture slate rows.
- Cost: logged fee; pnl per contract = 1 - ask - fee on win, -ask - fee on loss.
- Signal legs = eligible legs with nonzero shift (rest_diff != 0 for spread, short_count > 0 for total). Zero-shift legs are counted and reported but carry no test.

## Primary metric
- Log-loss of p_cand minus log-loss of p_iso (= model_p) on signal legs, game-clustered percentile bootstrap 95% CI (4000 draws, seed 20261212) and two-sided p.
- Secondary (descriptive): log-loss and Brier of p_cand vs ask; hit rate minus mean ask; ROI per $1 after fee on legs where the shift raises p for the leg's side; spread and total
  reported separately and pooled.
- Verdict (pooled spread+total, one test): PASS = CI upper < 0 AND p < 0.05 AND p_cand-vs-ask log-loss CI upper < 0. FAIL = primary CI lower > 0. Else INCONCLUSIVE.
  PASS is a candidate only, never a promotion or a live bet signal.

## Gate (refusal rule) and looks
- Score only when signal legs >= 150, distinct games >= 30 and distinct PT tip dates >= 3 (all settled). Otherwise print NEEDS_FORWARD_DATA with counts only.
- ONE look. Register it in `research/codex_manager/look_ledger/` (family `ncaab|alt_line|rest_fatigue`, sample id `ncaab_alt_rest_fatigue_fwd_dec12`) and commit that
  registration BEFORE scoring. This is look 1 of the family's 3-look cap (RULES.md); no existing ledger row uses this family. It does not touch
  `ncaab|game_winner|elo_margin_rest` (2 of 3 used; different target).
- Not touched: R803, fwd_dec3_altcoef, r223, r101/r119, Exp 166, any sealed cohort, altcoef_fwd_dec9 A1-A4.

## Known limits
- The frozen betas are near zero, so p_cand is almost identical to model_p; the most likely forward outcome is INCONCLUSIVE. That is the honest test of "the
  market/model already prices rest".
- Short rest is rare in NCAAB outside neutral-site tournaments and holiday events; signal-leg counts may take weeks to reach the gate.
- data/cbb/games.parquet is a live-updated working-tree file; the fit used the sha recorded in frozen_candidate.json, and fit_rows.csv.gz keeps the exact fit rows.
