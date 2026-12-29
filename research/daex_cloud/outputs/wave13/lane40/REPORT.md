# Lane 40 — Independent audit of Lane 36 marginal-leg comparison (CLA-581)

**ALL QUANTITATIVE RESULTS ARE SYNTHETIC.** This audit independently reproduces the synthetic deterministic books and arithmetic from Lane 36, and checks its guards and rules. It does **not** validate any real-world quote band, calibration, correlation, insurance value, or out-of-sample betting edge. Research only; no bets placed.

## 1. Audit scope and integrity

- Subject under audit: `outputs/lane36/` (`marginal_leg_transfer.py`, `sport_comparison.csv`, `REPORT.md`, `test_marginal_leg_transfer.py`).
- Read-only audit: `outputs/lane36/` was never modified; SHA-256 hashes were recorded before and after recomputation and matched. No `__pycache__` was created in `outputs/lane36/`.
- All audit outputs are strictly under `outputs/lane40/`. No database, network, secrets, holdout-window data, git push, or PR was used.
- Core six sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB; non-core sports rejected.
- Audit artifacts are committed locally only.

## 2. Independent recomputation method

1. **Independent pricing implementation:** audit code in `audit_lane36.py` implements its own multipliers, joint probabilities, EV, break-even and quote-band decisions; it does not call Lane 36 pricing/math functions.
2. **Deterministic book regeneration:** read the declared sport configurations from Lane 36 (`MASTER_SEED=360581`, `N_BOOKS_DEFAULT=1000`, `STAKE_DOLLARS=10.0`, Kalshi base 4→5, Dabble base 15→16, sport bands and seeds). Regenerated all **6,000 Kalshi books** (1,000 × 6 sports, base 4 + add 1) and all **6,000 Dabble exact-16 slips** (1,000 × 6 sports, base 15 + add 1) with an independent `random.Random` loop using the same declared draw order and sport-specific seed derivation.
3. **Full CSV comparison:** recomputed every field in `sport_comparison.csv` for every sport: **57 columns × 6 sports = 342 fields compared**, with absolute tolerance `1e-6` against the six-decimal CSV. Result: **342/342 matched, 0 disputed fields, max absolute diff `4.9878e-07`** (pure six-decimal rounding).
4. **Independent guards:** audit code independently materialized every regenerated slip and checked Kalshi rules (Protected Picks enabled, `*PROT` on every YES player prop, dollar-only stakes) and Dabble rules (exactly 16 legs, distinct events, explicit true independence flags).
5. **Adversarial guard probes:** invoked Lane 36's own guard functions on valid and invalid synthetic cases and checked that invalid cases raise the expected `ComboRuleError` / `DabbleRuleError` rather than passing silently.
6. **Rule checks:** checked synthetic-date acceptance/rejection against Lane 36 validator, non-core sport rejection, module configuration agreement with the CSV, stdlib-only imports, and absence of forbidden DB/network imports. Static AST scan found only stdlib imports: `__future__`, `argparse`, `csv`, `datetime`, `math`, `os`, `random`, `re`.

## 3. Reproduced vs. disputed findings

### Overall result

| Audit item | Result |
|---|---|
| Subject status | **`reproduced`** |
| Sports audited | NBA, NFL, NHL, NCAAB, NCAAF, MLB |
| Kalshi synthetic books audited | 6,000 / 6,000 valid |
| Dabble exact-16 synthetic slips audited | 6,000 / 6,000 valid |
| CSV fields compared / matched | 342 / 342 |
| Disputed fields | **0** |
| Max absolute diff vs CSV | `4.9878e-07` (CSV rounding tolerance `1e-6`) |
| Subject files unchanged | `true` |
| Guard audit all passed | `true` |
| Rule checks all passed | `true` |

### 3.1 Kalshi-style 4→5 legs — independently recomputed required metrics (all synthetic)

| Sport | Δ multiplier | Δ joint hit prob | Δ EV on $10 | Add rate | Band add rate low → high | Within-band flip rate | Decision changes with band? | Combo edge vs break-even |
|---|---:|---:|---:|---:|---|---:|---|---:|
| NBA | +4.664137 | -0.062383 | +$0.812448 | 1.000000 | 1.000 → 1.000 | 0.000000 | false | +0.030914 |
| NFL | +4.486869 | -0.053612 | -$0.092014 | 0.412000 | 1.000 → 0.000 | 1.000000 | true | -0.004163 |
| NHL | +5.479729 | -0.047770 | -$0.244312 | 0.327000 | 1.000 → 0.000 | 1.000000 | true | -0.010864 |
| NCAAB | +3.117062 | -0.057523 | -$0.258099 | 0.177000 | 1.000 → 0.000 | 1.000000 | true | -0.015782 |
| NCAAF | +4.050551 | -0.050341 | -$0.381136 | 0.000000 | 0.000 → 0.000 | 0.000000 | false | -0.020560 |
| MLB | +2.252110 | -0.055995 | -$0.607504 | 0.000000 | 0.000 → 0.000 | 0.000000 | false | -0.055818 |

These match Lane 36 `sport_comparison.csv` at the published six-decimal precision. Mid-band add rates also matched: NBA 1.000, NFL/NHL/NCAAB 0.000, NCAAF/MLB 0.000. Kalshi mean delta EV at band low/mid/high also matched all six sports within `1e-6`.

### 3.2 Dabble exact-16 sensitivity (15→16 legs) — independently recomputed required metrics (all synthetic)

| Sport | Δ multiplier | Δ joint hit prob | Δ EV on $10 | Add rate | Band add rate low → high | Within-band flip rate | Decision changes with band? | Combo edge vs break-even |
|---|---:|---:|---:|---:|---|---:|---|---:|
| NBA | +1116.759824 | -0.000546 | +$1.651721 | 1.000000 | 1.000 → 1.000 | 0.000000 | false | +0.000638 |
| NFL | +1005.693812 | -0.000231 | -$0.086741 | 0.377000 | 1.000 → 0.000 | 1.000000 | true | -0.000062 |
| NHL | +1817.150221 | -0.000116 | -$0.191810 | 0.314000 | 1.000 → 0.000 | 1.000000 | true | -0.000097 |
| NCAAB | +383.133562 | -0.000362 | -$0.189055 | 0.193000 | 1.000 → 0.000 | 1.000000 | true | -0.000377 |
| NCAAF | +775.355479 | -0.000166 | -$0.224248 | 0.000000 | 0.000 → 0.000 | 0.000000 | false | -0.000293 |
| MLB | +158.588831 | -0.000292 | -$0.215821 | 0.000000 | 0.000 → 0.000 | 0.000000 | false | -0.001725 |

### 3.3 Guard audit

- **Kalshi generated sum: 6,000/6,000 valid** by the independent guard checker; `kalshi_guard_valid_rate = 1.0` for every sport.
- **Kalshi invalid probes rejected by Lane 36 with `ComboRuleError`:** missing `*PROT` on a YES player prop; Protected Picks disabled; contracts stake; shares stake; percent stake; zero stake; boolean stake. Valid case accepted. (`stake_bool`, `stake_contracts`, `stake_shares`, `stake_percent`, `stake_zero`, `protected_picks_disabled`, `missing_star_prot` all `ok=true`.)
- **Dabble generated sum: 6,000/6,000 valid** by the independent guard checker; `dabble_guard_valid_rate = 1.0` for every sport.
- **Dabble invalid probes rejected by Lane 36 with `DabbleRuleError`:** 15 legs, 17 legs, missing independence flag, false independence flag, duplicate event. Valid 16-leg case accepted. All `ok=true`.
- **Exposure-cap ceiling-rung rule:** Lane 36 and this audit contain no ceiling-rung or exposure-cap logic, so the rule "switch to a different player rather than dropping to a tighter rung" is recorded as `not_applicable` rather than exercised or violated.

### 3.4 Rule and configuration audit

- Subject module configuration matches CSV bands/leg counts: no config issues.
- Date validator: accepts `2025-11-01` and `2026-12-26`; rejects `2026-12-27`, `2026-12-28`, `2027-01-15`, and `2027-02-25`; independent rule and Lane 36 behavior matched on all six test dates.
- Non-core sport rejection: SOCCER, TENNIS, UFC all rejected.
- Subject imports contain no forbidden DB/network modules and only stdlib.

### Disputed findings

**None.** Every required metric and every CSV field reproduced within rounding tolerance. The following are **clarifications/limitations, not disputes**:

1. **Synthetic only:** reproduced numbers are mathematical outputs of synthetic bands and seeds; they are not evidence of real sportsbook pricing or a real betting edge.
2. **CSV precision:** audit compares to six-decimal published CSV; full-precision recomputation differs at most `4.99e-07`, entirely rounding.
3. **Protected Picks payout insurance not modeled:** Lane 36 enforces the Protected Picks flag and `*PROT` markers but its primary math is all-legs-must-hit independent product; insurance payout value remains outside the reproduced result.
4. **Dabble band detail:** Lane 36 CSV stores Dabble add rates at low/high bands and flip rate, not Dabble mid-band / delta-EV-by-band means; audit recomputed extra band values internally and found no contradiction with any published CSV field.

## 4. Verified vs. hypothesized

| Claim | Status | Evidence |
|---|---|---|
| Lane 36 Kalshi/Dabble multiplier, joint-hit, EV, add-rate and band metrics reproduce | **Verified (synthetic/unit)** | 342/342 CSV fields match; 6,000+6,000 books recomputed |
| Lane 36 deterministic generator reproducibility | **Verified** | Independent RNG regeneration matches all reported means to CSV rounding |
| Kalshi guards enforce Protected Picks, `*PROT` on YES player props, dollar-only stakes | **Verified (independent + probes)** | 6,000 generated books pass independent guard; 7 adversarial invalid probes rejected |
| Dabble guards enforce exactly 16 legs and independence flags | **Verified (independent + probes)** | 6,000 generated slips pass; 5 adversarial invalid probes rejected |
| Synthetic-date/holdout rejection and core-six rejection | **Verified (unit)** | Date checks match all cases; soccer/tennis/UFC rejected |
| Stdlib-only and no DB/network imports in Lane 36 module | **Verified (static AST)** | Imports: `__future__`, `argparse`, `csv`, `datetime`, `math`, `os`, `random`, `re` |
| Audit did not modify Lane 36 | **Verified** | SHA-256 before/after unchanged; no `__pycache__` |
| Delta-EV threshold at quote shade 1.0 and quote-band flips | **Verified (synthetic algebra)** | Unit tests; per-sport add-rate patterns recomputed |
| Real quote bands, calibration, independence or actual positive EV | **Hypothesized only / not tested** | No real data, odds, databases or holdout values accessed |
| Protected Picks insurance potentially changes real marginal decisions | **Hypothesized only** | Not modeled in Lane 36 primary or this audit's reproduction; future preregistered work needed |
| Ceiling-rung exposure cap behavior | **Not applicable** | No rung/exposure logic exists in Lane 36 deliverables |

## 5. Preregistered out-of-sample scoring plan (future authorized lane)

1. **Freeze subject and scorer:** lock the Lane 36 commit/hashes from `audit_results.json` and this audit's independent formulas/decision rule (`ADD` iff marginal ΔEV > 0 with `1e-12` tolerance) before real-data access. Pre-register all six sports, quote-band estimators, guard rules, $10 synthetic stake, bootstrap seed, and BH q=0.10; no post-hoc sport or band tuning.
2. **Data boundaries:** use only real training/dev rows strictly before `2026-12-28`. Keep `2026-12-28..2027-02-25` untouched; a separate locked scorer may score it only after preregistration is committed. Any prospective evaluation after `2027-02-25` must be frozen before the first scored game. No databases/secrets/network from this lane; in the future lane use authorized pregame feeds only.
3. **Pregame calibration:** for each real leg, compute calibrated probability `p` from a model trained on prior rows only, with holdout/validation chronological separation. Reject same-day lookahead; require quote timestamps before event start. Estimate each sport's quote band from train/dev only and freeze it.
4. **Primary endpoint per sport:** mean paired out-of-sample **delta EV per $1 and per $10** for adding one leg, with paired bootstrap 95% CIs over slips and Benjamini-Hochberg FDR at q=0.10 across the six sports (and predeclared variants). Report delta multiplier, delta joint hit probability, add rate, quote-band low/mid/high decisions, and calibrated combo hit probability vs break-even (`P_combo - 1/M_combo`).
5. **Secondary scoring:** Brier/log-loss and ECE of calibrated leg/combo probabilities, 90th/95th-percentile right-tail calibration error, realized net return of ADD vs STOP counterfactual policies on held-out slips, and decision-flip rate across observed quote bands. Stratify by sport and by at least two independent chronological blocks; report all sports and all killed variants.
6. **Promotion/kill gates:** promote a sport add rule only if observed OOS delta EV is positive with bootstrap CI lower bound >0, BH q <= 0.10, calibration edge >=0 and no material ECE/tail degradation, direction stable across time blocks, and every slip passes guards. Otherwise kill/revert to STOP until re-preregistered.
7. **Guard gate:** every Kalshi slip must keep Protected Picks enabled, `*PROT` on every YES player prop, and dollar-only stakes; every Dabble slip must have exactly 16 legs with distinct events and explicit true independence flags. Run both Lane 36 guard implementation and this audit's independent guard checker; any disagreement or failure blocks slip construction. If exposure-cap ceiling-rung logic is ever added, switch player instead of using a tighter rung.

## 6. Files and reproduction

- `outputs/lane40/audit_lane36.py` — independent audit implementation (math, deterministic regeneration, guard probes, rule/static checks, JSON writer).
- `outputs/lane40/test_audit_lane36.py` — 19 deterministic unit tests.
- `outputs/lane40/audit_results.json` — machine-readable audit results: status, hashes, per-sport reported vs recomputed metrics, guard audit, rule checks, disputes.
- `outputs/lane40/REPORT.md` — this report.

Reproduce:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane40 -p 'test_*.py' -v
PYTHONDONTWRITEBYTECODE=1 python3 outputs/lane40/audit_lane36.py
```
