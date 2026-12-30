# Lane 1 — Multi-model code audit: Kalshi placement path

PERSONALITY: The Inspector — skeptical rigor; nothing flies that has not been checked twice.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.

Read COMMON_RULES.md first.

Goal: audit the Kalshi combo placement path for (a) enforcement of the absolute 60% fill/fair floor and (b) correct `protected_picks` handling. Produce findings ranked by severity, with a proposed patch for each.

Context snippets from `scripts/place_combo.py` (the full file is ~2,745 lines; audit the logic described here and design tests that the maintainers can run locally):
```python
QUOTE_EV_MIN = 1.05  # 1 + m with m >= 0.05; callers may raise this, not lower it
MAX_QUOTE_AGE_S = 90.0
ABSOLUTE_MIN_FILL_FAIR = 0.60  # CoS-101: never relaxed by owner_requested or best_effort_fill
MIN_PCT_OF_POSTED = ABSOLUTE_MIN_FILL_FAIR
...
OWNER_FILL_FAIR_MIN_UNDER_100X = 0.80
OWNER_FILL_FAIR_MIN_100X_PLUS = ABSOLUTE_MIN_FILL_FAIR
```
Receipt checks flag `receipt_<field>_below_absolute_floor (<v> < 0.60)`; `under_target` requires `allow_under_target` plus a reason.
A caller-supplied `fill_fair_floor` below `MIN_FILL_FAIR` sets `fill_fair_override = True` and logs a BUG-059 note (owner_requested tiered floor or caller min below default).
`protected_picks`: row gets True if passed; if absent, it is inferred as any leg with `protected_picks is True` or `is_protected_pick_leg(l)`. There is `apply_protected_picks_default(...)` (around line 1150) and `is_protected_pick_leg` (around line 1094); '*PROT' marks Protected Picks markets.

Standing rules to check against:
- fill/fair >= 60% must never be silently relaxed (e.g., to 40%); if requotes exhaust below 60%, log an explicit `under_target` exception.
- Every live placement must route through `scripts/place_combo.py` with non-null `combo_row` and `cash_before`; reject low-quote fills far below the tagged target multiple.
- Protected Picks default (Dec 25) must be reconciled explicitly on every wave.

Deliver: REPORT.md with an audit checklist, suspected bypass paths (ad-hoc placer scripts, override flags, rounding), a test matrix (boundary cases at 0.599/0.600/0.601, owner_requested, best_effort_fill, under_target), and patch sketches. Also write `audit_tests.py` with pure-function unit tests of the floor logic re-implemented from the spec above.
