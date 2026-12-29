# Promotion package: phase 3 matchup terms (Tue Dec 8 2026 3:33 PM PT)
**Status: NOT PROMOTED. All four terms are packaged only. None passes the documented gate today.**

## The documented gate (what I found)
1. BLAINE_STANDING_ORDERS, coaching Nov 29: "Research rounds on already-seen data are not proof. **A promotion needs a rule preregistered before the games and scored only on games that settle after it.**"
2. Standing orders: "validate OOS, correct for multiple tests, promote only what replicates". I apply Holm across the 4 terms.
3. scripts/fit_cal_blend.py, the walk-forward gate for the calibration layer: "live only if every forward holdout slate with at least 30 graded rows beats [the comparator] on Brier AND log loss" (MIN_NIGHT_N=30).
4. research/calibration_registry/README.md: the active release has zero operational certificates. "Future promotion requires a separately audited release." A file entry alone cannot activate a probability.
5. The promotion mechanism for the calibrated probability is data/iteration/cal_blend_v1.json, written only by scripts/fit_cal_blend.py and read by engine/cal_blend.py. It has no slot for extra features. **No designated queue or config lets these terms go live without editing git-tracked engine source**, and I'm not allowed to do that. So promotion is by patch only.

## Gate results
Data: Nov 15-Dec 7, already seen. Script: p3_gate.py; output: phase3_gate.json. G1 = every night with n >= 30 beats B1 on Brier AND LL. G2 = pooled game-clustered CI below 0 on both metrics, Holm p < 0.05. G3 = at least 7 evaluable nights.

| term | WF n (games) | G1 nights pass | pooled dBrier [CI] | pooled dLL [CI] | Holm p | G3 | retro verdict | prospective (rule 1) |
|---|---|---|---|---|---|---|---|---|
| nba_form_ewm3 | 11,710 (114) | 15/17 (fails Nov 23, Nov 28) | -0.00129 [-0.00200,-0.00057] | -0.00282 [-0.00427,-0.00127] | 0.0016 | yes | **FAIL** (G1 only) | PENDING |
| nba_b2b | 12,249 (114) | 13/17 | -0.00026 [-0.00056,+0.00004] | -0.00054 [-0.00116,+0.00008] | 0.268 | yes | FAIL | PENDING |
| nhl_b2b_side | 5,405 (127) | 8/16 | +0.00041 [-0.00024,+0.00108] | +0.00086 [-0.00046,+0.00223] | 0.447 | yes | FAIL | PENDING |
| nhl_points_under_cal (scope: NHL points rows) | 1,014 | 6/12 (4 insufficient) | +0.00033 [-0.00141,+0.00214] | +0.00060 [-0.00319,+0.00442] | 0.757 | yes | FAIL | PENDING |

The prospective rule is also unmet for every term. The rule and coefficients were preregistered and frozen in commit **a7f990528 (Dec 8 2026, 3:29 PM PT)**, before Dec 8 tips. Forward scoring starts with Dec 8 games.

## What would promote a term (and who must do it)
1. **Forward gate passes.** Run `cd research/matchup_features && nice python3 p3_forward.py --refresh-logs` after each slate settles. Add `--fetch-nhl-toi` for the NHL terms that need TOI; none of the four do. Verdict PASS requires G1, G2 and G3 on Dec 8+ games only. With about 4,000 NBA rows a week, G3 needs at least 7 nights.
2. **A human or Codex-run code change outside my lane** applies `promotion_patch.diff`. Check first with `git apply --check research/matchup_features/promotion_patch.diff`; it applies cleanly as of this commit. The patch:
   - adds engine/matchup_terms.py, where each term is a logistic layer on logit(model_prob), at most one live term per league, failing closed;
   - adds data/iteration/matchup_terms_v1.json with the frozen params and every term set to **live:false**;
   - adds an optional `ctx` argument to engine/cal_blend.cal_prob, with no behavior change when ctx is None.
3. **Feed the features.** The callers that compute cal_p must pass `ctx`, and nothing does yet. For nba_form_ewm3 that means projected_stat (already in the pick row) plus f_ewm3, the EWM hl3 of the market stat over prior box scores (code: p2_form.form_feats). The b2b terms need schedule flags (code: features.schedule, p3_data.nhl_b2b). Wiring the caller is the remaining integration step, and I have not done it because it means editing pipeline source.
4. **Flip** `live: true` for the passing term in data/iteration/matchup_terms_v1.json. Per the registry README, also cut an audited calibration-registry release if cal_p is to drive admission.
5. **Restart:** none needed for the JSON flip if callers re-read the file. Any change to the :8787 app process needs Blaine's explicit words, per the standing orders.

## Rollback
- Set `live: false` (or delete data/iteration/matchup_terms_v1.json). adjust() then returns None, and cal_prob falls back to cal_blend unchanged.
- Full rollback: `git apply -R research/matchup_features/promotion_patch.diff`.
- Raw model_prob is never overwritten.

## Effects to know before flipping
- **nba_form_ewm3:** spreads NBA probabilities out (more rows above 60%) and stays calibrated through 75% (walk-forward 70-75 band: n=119, 72.2% predicted / 74.8% hit). It is fit on Dabble rows only.
- **nhl_points_under_cal:** on the logged Kalshi KXNHLPTS NO legs (n=191) it over-shrinks. Hit 83.8%, raw model 86.3%, B1 81.6%, term 79.2%. Brier: ask 0.1286, raw 0.1310, B1 0.1309, term 0.1323. Term vs B1 dBrier +0.00149 [-0.00282,+0.00537], i.e. worse. It moves Cagnoni Dec 8 from 75.5% (B1 71.0%) to **64.9%**, toward the 57% ask.
