Create a new local branch daex/lane30-nfl-skill-leg-rules from HEAD (do NOT edit any earlier lane folders or briefs, do NOT push to remote, do NOT open any PR). Place all new files strictly under outputs/lane30/.

# Lane 30 — NFL Skill Usage Leg-Selection Rules Engine (CLA-318..320)
Read COMMON_RULES.md first.

Scope: Core 6 sports ONLY (NBA, NFL, NHL, NCAAB, NCAAF, MLB — reject soccer, tennis, UFC, or any other sport). Zero overlap with Lane 15 (prototype feature computation) or active CLA-291..301 work. Strictly standalone Python 3 stdlib using synthetic data ONLY (zero DBs, zero secrets, zero network calls, zero git push, zero PRs). Pre-holdout cutoff: strictly BEFORE 2026-12-28 (reject any row dated 2026-12-28..2027-02-25).

## Objective
Translate the 3 queued NFL skill-player usage topics into an explicit, executable **leg-selection, veto, exposure-cap & independence rules engine** for:
- **Kalshi protected combos** (`100x`, `250x`, `500x`, `1000x` ladders): Protected Picks enabled, `*PROT` mandatory on YES player props, dollar-only stakes, player-substitution on exposure cap (never drop to a tighter rung).
- **Dabble 16-leg slips**: ALWAYS exactly 16 legs, max-per-game & correlated QB/WR/RB/TE stack limits, dollar-only stakes.
- Prioritize **true leg hit probability and calibration over quote EV**.

## Rule Modules to Build
1. **CLA-318 — First-read target share** (WR/TE alpha role floor, target-volume stability, small-sample Bayesian shrinkage trap check, decoy/route-only veto, Kalshi ladder tiering vs Dabble anchor eligibility).
2. **CLA-319 — Red-zone snap share** (RB/WR/TE TD & alt-scoring eligibility, goal-line package split & vulturing veto, quarterback rush-TD cannibalization discount, opponent RZ defense adjustment).
3. **CLA-320 — 8+ defender box rate** (RB rushing-yard / explosive-run veto vs play-action WR boost, game-script sensitivity, pregame OL/QB availability gate).

## Deliverables under `outputs/lane30/`
- `skill_leg_rules.py` (pure Python 3 stdlib rule engine, shrinkage helper, correlation/independence guard, substitution router, shadow-output JSON schema)
- `test_skill_leg_rules.py` (at least 12 deterministic unit tests covering CLA-318/319/320 thresholds, Bayesian shrinkage, TD cannibalization, stacked-box flip rule, `*PROT` & 16-leg Dabble enforcement, exposure-cap player switch, holdout date rejection, non-core-6 rejection)
- `worked_examples.json` (concrete synthetic pass/veto/substitute examples across `100x/250x/500x/1000x` Kalshi ladders and a 16-leg Dabble slip)
- `REPORT.md` (exact rule tables, thresholds, worked examples, verified vs hypothesized assumptions, preregistered chronological walk-forward validation plan reporting hit rate / calibration / Brier / ECE / sample sizes)

Verify all tests pass with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane30 -p 'test_*.py' -v`, LF-only line endings, no `__pycache__`, and commit ONLY `outputs/lane30/` locally (NO git push, NO PR).
