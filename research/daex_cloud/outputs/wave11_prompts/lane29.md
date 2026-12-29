Create a new local branch daex/lane29-nfl-qb-leg-rules from HEAD (do NOT edit any earlier lane folders or briefs, do NOT push to remote, do NOT open any PR). Place all new files strictly under outputs/lane29/.

# Lane 29 — NFL QB Leg-Selection Rules Engine (CLA-312..317)
Read COMMON_RULES.md first.

Scope: Core 6 sports ONLY (NBA, NFL, NHL, NCAAB, NCAAF, MLB — reject soccer, tennis, UFC, or any other sport). Zero overlap with Lane 14 (prototype feature computation) or active CLA-291..301 work. Strictly standalone Python 3 stdlib using synthetic data ONLY (zero DBs, zero secrets, zero network calls, zero git push, zero PRs). Pre-holdout cutoff: strictly BEFORE 2026-12-28 (reject any row dated 2026-12-28..2027-02-25).

## Objective
Translate the 6 queued NFL QB leg-selection topics into an explicit, executable **leg-selection & veto rules engine** for:
- **Kalshi protected combos** (`100x`, `250x`, `500x`, `1000x` ladders): Protected Picks MUST stay enabled, `*PROT` MUST stay mandatory on every YES player prop, dollar-only stakes (no units), exposure cap enforced by switching to a different player rather than dropping to a tighter rung.
- **Dabble 16-leg slips**: ALWAYS exactly 16 legs, independence requirements enforced across correlated QB/WR/game pairs, dollar-only stakes.
- Prioritize **true leg hit probability and calibration over quote EV**.

## Rule Modules to Build
1. **CLA-312 — QB off-target / inaccurate throw %** (rolling, opponent-adjusted, minimum pass-attempt floor, veto thresholds for pass-yard/completion/TD props).
2. **CLA-313 — Directional overthrows vs underthrows** (deep vs intermediate target depth split, INT/big-time-throw/air-yards mismatch flags).
3. **CLA-314 — Catchable target rate** (separates QB ball placement from WR drop noise; inclusion thresholds & shrinkage for low-sample games).
4. **CLA-315 — Time-to-throw vs opponent pressure** (sack/throwaway/scramble spillover, OL injury shock adjustment, prop-direction veto).
5. **CLA-316 — Opponent blitz rate and QB response** (blitz-EPA/comp% delta, hot-read TE/slot boost vs deep-shot veto).
6. **CLA-317 — QB scramble rate vs man coverage** (rushing-yard/attempts boost vs passing-volume cap, correlation penalty when pairing QB rushing + WR receiving).

## Deliverables under `outputs/lane29/`
- `qb_leg_rules.py` (pure Python 3 stdlib rule engine + validator + substitution router + shadow-output JSON schema)
- `test_qb_leg_rules.py` (at least 12 deterministic unit tests covering inclusion/veto thresholds, `*PROT` enforcement, Dabble 16-leg check, exposure-cap player substitution, holdout rejection, non-core-6 rejection, small-sample shrinkage, and worked examples)
- `worked_examples.json` (concrete synthetic pass/veto/substitute examples across `100x/250x/500x/1000x` Kalshi ladders and a 16-leg Dabble slip)
- `REPORT.md` (exact thresholds, rule table, worked examples, verified vs hypothesized assumptions, preregistered chronological walk-forward validation plan with hit rate / Brier / ECE / sample sizes)

Verify all tests pass with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane29 -p 'test_*.py' -v`, LF-only line endings, no `__pycache__`, and commit ONLY `outputs/lane29/` locally (NO git push, NO PR).
