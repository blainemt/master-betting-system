Create a new local branch daex/lane31-combo-marginal-mlb-hook from HEAD (do NOT edit any earlier lane folders or briefs, do NOT push to remote, do NOT open any PR). Place all new files strictly under outputs/lane31/.

# Lane 31 — Kalshi Combo Marginal-Leg Rules & MLB Fatigue/TTO Quick-Hook Integration (CLA-302..308)
Read COMMON_RULES.md first.

Scope: Core 6 sports ONLY (NBA, NFL, NHL, NCAAB, NCAAF, MLB — reject soccer, tennis, UFC, or any other sport). Zero overlap with active/in-progress CLA-291..301 work. Strictly standalone Python 3 stdlib using synthetic data ONLY (zero DBs, zero secrets, zero network calls, zero git push, zero PRs). Pre-holdout cutoff: strictly BEFORE 2026-12-28 (reject any row dated 2026-12-28..2027-02-25).

## Objective
Implement a unified shadow-ready Python 3 stdlib prototype covering the 7 queued implementation-prototype backlog items:
1. **CLA-302** — Marginal effect of adding one leg (best quote): exact delta-multiplier, delta-joint_hit_prob, delta-EV, break-even marginal hit probability, and stopping rule when marginal calibration hurts true win rate.
2. **CLA-303** — By-series tight-liquidity gate (Dec 26 template): bid-ask spread, depth, quote staleness, and thin-market veto thresholds per core-6 series.
3. **CLA-304** — GB-145 Findings rule engine: deterministic pass/warn/veto evaluation for booster eligibility, independence checks, `*PROT` mandatory flag, Protected Picks ON, dollar-only stakes, and exposure-cap player substitution.
4. **CLA-305** — Booster-leg counts: optimal & hard-cap booster count per target ladder (`100x/250x/500x/1000x`) and sensitivity table showing hit-prob dilution vs multiplier lift.
5. **CLA-306** — Kalshi combo eligibility gate: single deterministic check for what can enter a combo right now (core-6 sport, PIT timestamp pre-holdout, `*PROT` on YES player props, liquidity pass, no duplicate/conflicting event legs).
6. **CLA-307** — MLB velocity and spin decline (MLB-05): rolling pitch-group velo/spin drop detector, fatigue flag, minimum pitch floor, future-dated row rejection.
7. **CLA-308** — MLB manager third-time-through (TTO) quick-hook index (MLB-04): manager hook propensity score, expected pitcher outs/Ks cap adjustment, bullpen-freshness modifier.

## Deliverables under `outputs/lane31/`
- `combo_and_mlb_hook.py` (pure Python 3 stdlib engine with shadow-output JSON schema compatible with parlay builder, Dabble 16-leg builder & pre-bet audit)
- `test_combo_and_mlb_hook.py` (at least 14 deterministic unit tests covering CLA-302..308, leakage rejection, Dec 28–Feb 25 holdout guard, non-core-6 rejection, `*PROT` enforcement, dollar-only stakes, MLB fatigue/hook edge cases)
- `shadow_sample.json` (example serialized shadow output + marginal-leg sensitivity table)
- `REPORT.md` (feature definitions, exact thresholds, shadow-output schema, synthetic walk-forward metrics honestly labeled synthetic, promotion criteria)

Verify all tests pass with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane31 -p 'test_*.py' -v`, LF-only line endings, no `__pycache__`, and commit ONLY `outputs/lane31/` locally (NO git push, NO PR).
