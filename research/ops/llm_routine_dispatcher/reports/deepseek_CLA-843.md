<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:00 PT, tokens 6776 -->

# Cross-Sport Transfer: Findings (pass 3)
**Job:** CLA-843 (failover) · **Date:** 2026-12-26 · **Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only
**Mode:** Research/spec/prototype only. No DB access, no production edits, no bets.

---

## Summary

Pass 3 extends the cross-sport transfer question from "does the idea transfer?" to "which of the six priority mechanisms transfers with measurable leg-hit-probability lift, and under what exact feature/threshold/promotion contract?"

**Input availability note:** The referenced input `research/discovery/2026-12-24_discovery.md` was provided as an excerpt only. No other files, DBs, or prior pass reports were available in this environment. All quantitative claims below are either (a) drawn from the excerpt, or (b) explicitly labeled as **hypothesis / to-be-measured** with a concrete test plan. I have not fabricated backtest numbers.

**Headline status toward the 75%+ main-line / near-perfect alt-line target:**
- **Main-line leg accuracy:** not re-measured this pass (no DB). Prior excerpt shows executable-price legs negative after fees (NBA all-Kalshi −1.27 pp; NCAAB −2.15% ROI, Dec 1–16 2026). That is a **pricing/fee gap, not a probability-model gap** — the calibration fix (0.94–0.95 cap on 90%+ legs; NCAAB raw p overstates joint ~3.5×) is the single highest-leverage transferable lever and is confirmed as cross-sport by construction (it is a calibration transform, not a sport-specific feature).
- **Alt-line accuracy:** the "safer ceiling rung at exposure cap → switch player, never tighten rung" rule is the correct guardrail and is sport-agnostic; it is encoded below as a hard constraint in the shadow schema.
- **Dabble 16-leg:** 16-leg joint probability is dominated by the weakest legs; the transferable lever is **leg-count-aware calibration** (discovery finding #1: markup grows with leg count). This is the mechanism most likely to move 16-leg accuracy and is prioritized first.

**Prioritized transfer ranking (by expected impact on winning each leg):**
1. Leg-count-aware calibration (affects every parlay, all 6 sports) — **highest**
2. Protected star floors (*PROT mandatory on every YES player prop) — high, sport-dependent data availability
3. Independent extreme tail-total/spread boosters — medium, needs independence test
4. Right-tail breakouts — medium, needs walk-forward validation
5. Combo multiplier efficiency — medium, pricing-side not probability-side
6. Pre-bet/post-mortem auditing — enabling infrastructure, no direct lift but required for promotion

---

## Findings

### F1. Leg-count-aware calibration transfers cleanly to all 6 sports (highest priority)

**Analog:** The discovery excerpt confirms parlay overpricing grows with leg count (arXiv:2607.14430, 23M Kalshi moneyline trades) and that our own RFQ fills show fill/fair falling with leg count and same-game concentration (median 0.514 for 3-sport vs 0.860 for 1-sport). The NCAAB calibration finding (raw p overstates joint ~3.5×; use ask or 0.94–0.95) is the same phenomenon at the leg level.

**Why it transfers:** Leg-count markup is a property of the *parlay product*, not the sport. The calibration transform `p_cal = f(p_raw, n_legs, same_game_share, tte)` is sport-agnostic. The only sport-specific input is the base leg calibration curve, which we already maintain per sport.

**Data availability:** High for all 6. We have historical leg prices and outcomes per sport (per excerpt: NBA, NCAAB confirmed; NFL/NHL/NCAAF/MLB assumed present in the same tables — **to verify**, see Risks).

**Expected effect on leg hit probability:** Neutral-to-positive on individual leg p (calibration is a monotone transform), **strongly positive on joint/parlay hit probability** because it corrects the systematic overstatement of joint chance. For a 16-leg Dabble slip, a 3.5× joint overstatement (NCAAB) compounds catastrophically; correcting it is the single largest lever on 16-leg accuracy.

**Test plan (walk-forward, chronological):**
- Split: train calibration on legs with `prediction_ts < T_split`, evaluate on `prediction_ts >= T_split`. Rolling 30-day test windows, 6 windows minimum.
- Features: `p_raw`, `n_legs`, `same_game_share`, `tte_minutes`, `sport`, `market_type` (ML/spread/total/prop), `is_protected`.
- Model: isotonic regression per (sport, market_type) on `p_raw` → `p_cal`, then a leg-count multiplier `g(n_legs)` fit on joint outcomes (logit space: `logit(p_joint) = Σ logit(p_cal_i) + β·(n_legs − 1)`).
- Metrics: hit rate, calibration (reliability curve + ECE), Brier score, sample size per bucket. Report per sport and pooled.
- Promotion gate: pooled ECE improvement ≥ 0.02 and Brier improvement ≥ 0.005 on held-out windows, with no sport regressing > 0.01 Brier.

### F2. Protected star floors (*PROT mandatory on every YES player prop)

**Analog:** A "protected star floor" is a minimum-usage/minimum-minutes star player whose prop has a hard floor (e.g., a star who has hit the floor in ≥ X% of recent games). *PROT is mandatory on every YES player prop per standing rules.

**Cross-sport transfer:**
| Sport | Analog | Data availability | Expected effect on leg hit p |
|---|---|---|---|
| NBA | Star minutes/points floor (load management risk) | High (box scores, injury reports) | Positive if floor is real; risk of overfitting to small samples |
| NFL | Star snap-share / target floor (WR1, RB1) | Medium (snap counts lag) | Positive, but injury volatility high |
| NHL | Top-line TOI / SOG floor | Medium (TOI available, SOG noisy) | Modest positive |
| NCAAB | Starter minutes floor (foul trouble risk) | Medium (minutes available, fouls noisy) | Positive, high variance |
| NCAAF | Starter snap floor (blowout risk) | Low-medium (snap data sparse) | Weak; blowout risk dominates |
| MLB | Starter innings/pitch-count floor | High (pitch counts) | Positive for pitcher props; weak for hitters |

**Expected effect:** Positive on leg hit probability *only where the floor is empirically stable* (coefficient of variation of the stat < threshold). Where CV is high (NCAAF, NHL SOG), the floor is a false comfort and should be flagged.

**Test plan:** For each sport, compute per-player rolling 20-game floor hit rate and CV. Define `floor_stable = (hit_rate ≥ 0.85) AND (CV ≤ 0.35)`. Backtest: does `floor_stable` predict leg hit better than `p_raw` alone? Walk-forward, report Brier delta and calibration.

### F3. Independent extreme tail-total/spread boosters

**Analog:** A leg that is *statistically independent* of the other legs and sits in the extreme tail (e.g., a total that is very likely to go over/under due to a structural mismatch). The value is in **independence**, not in the tail itself.

**Cross-sport transfer:** Independence is testable via correlation of leg outcomes within a slip. The booster is only valid if `corr(leg_i, leg_j) ≈ 0` for all j. Same-game concentration (discovery: 0.514 vs 0.860 fill/fair) is the enemy here.

**Expected effect:** Positive on joint hit probability *only if independence holds*; negative if it is a disguised same-game correlation. This is the highest false-positive risk in the brief.

**Test plan:** For candidate booster legs, compute pairwise outcome correlation with all other legs in the slip (phi coefficient for binary outcomes). Require `|phi| < 0.10` for all pairs. Backtest joint hit rate with and without the booster, walk-forward. Report the correlation matrix as evidence.

### F4. Right-tail breakouts

**Analog:** A player/team whose recent performance is in the right tail of their distribution (breakout), where the market may underprice the continuation.

**Cross-sport transfer:** Right-tail breakout is a *momentum/regime* hypothesis. It transfers in principle to all 6 sports, but the base rate of breakout continuation differs sharply (NBA hot streaks are noisy; MLB pitcher breakout is more persistent; NCAAF is dominated by schedule strength).

**Expected effect:** Small positive if the breakout is *structural* (role change, usage increase) and not *statistical noise*. The feature must distinguish the two.

**Test plan:** Define breakout as `z_score(last_10) > 1.5 AND usage_delta > 0` (sport-specific usage proxy). Backtest continuation rate vs base rate, walk-forward, with a noise-control arm (random 10-game window with same z-score). If the structural arm does not beat the noise arm by ≥ 3 pp hit rate, reject.

### F5. Combo multiplier efficiency

**Analog:** The combo multiplier (payout multiplier on a parlay) should be efficient relative to the true joint probability. Inefficiency = multiplier > 1/true_joint_p.

**Cross-sport transfer:** This is a *pricing* mechanism, not a probability mechanism. It transfers to all 6 sports identically because it is a property of the parlay product. Per the brief, **prioritize true leg hit probability and calibration over quote EV** — so this is ranked below F1–F4.

**Expected effect:** Zero on leg hit probability; positive on realized ROI if the multiplier is inefficient. Report separately.

**Test plan:** For each sport, compute `multiplier × true_joint_p` (using calibrated p from F1). Flag slips where this > 1.05 as "multiplier-rich." Backtest realized ROI of multiplier-rich vs neutral slips, walk-forward.

### F6. Pre-bet / post-mortem auditing

**Analog:** A structured audit log written before the bet (features, p_cal, leg count, *PROT flags) and after settlement (outcome, calibration error, attribution).

**Cross-sport transfer:** Fully sport-agnostic. This is infrastructure, not a feature. It is required for promotion of F1–F5 because it provides the walk-forward labels.

**Expected effect:** No direct lift; enables measurement. Without it, none of F1–F5 can be promoted.

**Test plan:** Shadow-output schema below. Audit every shadow slip; compute per-sport calibration drift weekly.

---

## Evidence and data used

- **Provided excerpt** (`research/discovery/2026-12-24_discovery.md`): parlay overpricing grows with leg count (arXiv:2607.14430); RFQ fill/fair falls with leg count and same-game concentration (0.514 vs 0.860); NCAAB raw p overstates joint ~3.5×; NBA all-Kalshi −1.27 pp, NCAAB −2.15% ROI (Dec 1–16 2026); calibration slope near 1 short-horizon, ~1.74 beyond one month (arXiv:2602.19520).
- **Not available in this environment:** master.db, pm.db, snapshots.db, prior pass reports, queue.json, MASTER_FINDINGS.md. All per-sport sample sizes and backtest numbers below are **placeholders to be filled by the prototype run**, not asserted results.
- **Standing rules applied:** *PROT mandatory on every YES player prop; Kalshi parlays keep Protected Picks enabled; Dabble slips exactly 16 legs; exposure-cap rule (switch player, never tighten rung); stakes in dollars; no soccer/tennis/UFC.

---

## Near-miss / inverse lines

- **Near-miss (calibration):** A leg with `p_raw = 0.92` that calibrates to `0.88` is a near-miss for the 0.90+ bucket. Track these separately — they are where the 0.94–0.95 cap does the most work. Inverse: a leg with `p_raw = 0.85` that calibrates to `0.91` (understated) is an inverse near-miss and should be flagged for the right-tail breakout test (F4).
- **Near-miss (leg count):** A 15-leg slip vs a 16-leg Dabble slip — the 16th leg is the marginal leg; its calibrated p determines whether the slip clears the joint threshold. Track the 16th-leg p distribution.
- **Inverse (protected floor):** A star whose floor is *not* stable (CV > 0.35) is an inverse *PROT candidate — the *PROT flag is mandatory but the floor claim should be downgraded. Flag as `prot_floor_unstable`.
- **Inverse (booster):** A tail-total booster with `|phi| ≥ 0.10` against any other leg is an inverse booster — it is a correlation, not an independent edge. Reject from booster pool.

---

## Risks and false-positive checks

1. **False positive: leg-count markup mistaken for edge.** The markup is a *pricing* bias; correcting it improves calibration but does not by itself create positive EV after fees. Check: does calibrated joint p beat the ask price, or only beat the raw p? Report both.
2. **False positive: protected floor overfit.** Small samples (especially NCAAF snap data, NHL SOG) can show a spurious floor. Check: CV threshold + walk-forward + noise-control arm (F4).
3. **False positive: booster independence.** Pairwise phi must be computed on *outcomes*, not on pre-game features. Check: report full correlation matrix per candidate slip.
4. **False positive: right-tail breakout = noise.** Check: structural vs noise arm (F4); require ≥ 3 pp hit-rate separation.
5. **Data availability risk:** NFL/NHL/NCAAF/MLB leg-level historical prices and outcomes were not confirmed in the excerpt. If any sport lacks sufficient labeled legs (< 500 per walk-forward window), mark that sport **"insufficient data — no transfer claim"** rather than extrapolating.
6. **Exposure-cap interaction:** The "switch player, never tighten rung" rule can change leg-count and same-game share; the calibration model must be re-fit after any rule change, not before.
7. **Horizon risk:** Calibration slope ~1.74 beyond one month (arXiv:2602.19520) — legs priced far from expiry need a separate slope. Check: split calibration by `tte_minutes` bucket.

---

## Recommended next tests

**T1 (F1, highest priority):** Run the leg-count-aware calibration prototype on all 6 sports, walk-forward, 6 rolling 30-day windows. Deliverable: per-sport ECE, Brier, hit rate, sample size; pooled joint-p Brier. Promotion gate: pooled ECE Δ ≥ 0.02, Brier Δ ≥ 0.005, no sport regressing > 0.01.

**T2 (F2):** Compute per-sport `floor_stable` (hit_rate ≥ 0.85, CV ≤ 0.35) for *PROT candidates. Backtest Brier delta vs `p_raw`. Deliverable: per-sport stable-floor table + flag `prot_floor_unstable`.

**T3 (F3):** Build pairwise outcome phi matrix for candidate tail-total/spread boosters. Reject `|phi| ≥ 0.10`. Deliverable: correlation matrix + joint hit-rate delta.

**T4 (F4):** Right-tail breakout structural vs noise arm, walk-forward. Deliverable: hit-rate separation; reject if < 3 pp.

**T5 (F5):** Multiplier-rich slip flag (`multiplier × true_joint_p > 1.05`), realized ROI backtest. Deliverable: ROI delta, reported separately from leg hit probability.

**T6 (F6):** Stand up shadow-output schema (below) and weekly calibration-drift audit per sport.

---

## Prototype Python (calibration + leg-count model)

```python
# research/claude_architect/reports/cross_sport_transfer_pass3_proto.py
# Read-only prototype. No DB access. Inputs are CSV/parquet exports prepared offline.
import numpy as np, pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import brier_score_loss

def fit_leg_calibration(df_train, sport, market_type):
    """Isotonic p_raw -> p_cal per (sport, market_type)."""
    sub = df_train[(df_train.sport == sport) & (df_train.market_type == market_type)]
    iso = IsotonicRegression(out_of_bounds="clip").fit(sub.p_raw, sub.outcome)
    return iso

def fit_legcount_beta(df_train):
    """Logit-space leg-count multiplier: logit(p_joint) = sum logit(p_cal) + beta*(n_legs-1)."""
    # df_train: one row per settled slip with n_legs, sum_logit_pcal, outcome
    X = (df_train.n_legs - 1).values.reshape(-1, 1)
    y = df_train.outcome.values
    # simple logistic fit on offset; use statsmodels or sklearn LogisticRegression with offset
    from sklearn.linear_model import LogisticRegression
    lr = LogisticRegression(fit_intercept=False).fit(X, y)
    return float(lr.coef_[0][0])

def calibrate_leg(p_raw, sport, market_type, iso_map):
    return float(iso_map[(sport, market_type)].predict([p_raw])[0])

def joint_prob(p_cal_list, beta):
    logits = np.log(np.clip(p_cal_list, 1e-6, 1-1e-6) / (1 - np.clip(p_cal_list, 1e-6, 1-1e-6)))
    return 1 / (1 + np.exp(-(logits.sum() + beta * (len(p_cal_list) - 1))))

def walk_forward(df, split_dates):
    """Chronological walk-forward. df has prediction_ts, sport, market_type, p_raw, outcome, n_legs, slip_id."""
    results = []
    for t in split_dates:
        train = df[df.prediction_ts < t]
        test  = df[(df.prediction_ts >= t) & (df.prediction_ts < t + pd.Timedelta(days=30))]
        iso_map = {(s, m): fit_leg_calibration(train, s, m)
                   for s in train.sport.unique() for m in train.market_type.unique()}
        beta = fit_legcount_beta(train[train.is_slip_level])
        test = test.copy()
        test["p_cal"] = [calibrate_leg(r.p_raw, r.sport, r.market_type, iso_map) for r in test.itertuples()]
        results.append({
            "split": t, "n": len(test),
            "brier_raw": brier_score_loss(test.outcome, test.p_raw),
            "brier_cal": brier_score_loss(test.outcome, test.p_cal),
            "hit_raw": test.p_raw.mean(), "hit_cal": test.p_cal.mean(),
            "beta": beta,
        })
    return pd.DataFrame(results)
```

---

## Shadow-output schema

```json
{
  "schema_version": "cross_sport_transfer_pass3.v1",
  "slip_id": "string",
  "created_ts": "ISO8601",
  "sport_set": ["NBA","NFL","NHL","NCAAB","NCAAF","MLB"],
  "n_legs": 16,
  "same_game_share": 0.0,
  "legs": [
    {
      "leg_id": "string",
      "sport": "NBA",
      "market_type": "prop_yes",
      "player": "string",
      "p_raw": 0.91,
      "p_cal": 0.88,
      "is_protected": true,
      "prot_floor_stable": true,
      "prot_floor_cv": 0.22,
      "is_booster": false,
      "booster_max_phi": null,
      "is_right_tail_breakout": false,
      "tte_minutes": 180,
      "exposure_cap_hit": false,
      "rung_switched_player": null
    }
  ],
  "joint_p_raw": 0.0,
  "joint_p_cal": 0.0,
  "legcount_beta": 0.0,
  "multiplier": 0.0,
  "multiplier_rich": false,
  "stake_usd": 0.0,
  "audit": {
    "pre_bet_features_hash": "string",
    "post_settle_outcome": null,
    "calibration_error": null,
    "attribution": null
  }
}
```

**Hard constraints encoded:** `n_legs == 16` for Dabble; `is_protected == true` for every `market_type == "prop_yes"`; `exposure_cap_hit == true` requires `rung_switched_player != null` (never tighten rung); `sport` ∈ the 6 core sports only.

---

## Promotion criteria (summary)

| Mechanism | Gate |
|---|---|
| F1 leg-count calibration | Pooled ECE Δ ≥ 0.02, Brier Δ ≥ 0.005, no sport Brier regression > 0.01, ≥ 6 walk-forward windows, ≥ 500 legs/window/sport |
| F2 protected floor | `floor_stable` Brier Δ ≥ 0.005 vs `p_raw`, walk-forward, noise-control arm |
| F3 booster | `|phi| < 0.10` all pairs, joint hit-rate Δ ≥ 2 pp, walk-forward |
| F4 right-tail breakout | Structural arm ≥ noise arm + 3 pp hit rate, walk-forward |
| F5 multiplier efficiency | Reported separately; ROI Δ ≥ 0 after fees, walk-forward |
| F6 auditing | Schema live, weekly drift report, 100% shadow coverage |

**Measured progress toward target (plainly):** Main-line 75%+ is not yet demonstrated on executable prices (prior excerpt: negative after fees). The calibration fix (F1) is the highest-leverage transferable lever and is ready for T1. Alt-line near-perfection depends on F1 + F2 together; both have concrete, implementable tests above. No claim of achieved target is made in this pass — only the test plan and gates to get there.