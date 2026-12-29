# Lane 1 - Kalshi Placement Path Audit

## Scope and method

The available sources are `bundles/COMMON_RULES.md`, `bundles/LANE1_placement_audit.md`, and the tracked repository README. The lane brief supplies only selected placement snippets; no `scripts/place_combo.py`, live placement scripts, database, or transaction data are present locally.

This is a static, research-only audit. It does not place bets or access external systems.

## Executive finding

The highest-risk condition is likely a split between **target floor** and **absolute floor**. Owner tiering, caller overrides, best-effort mode, and under-target handling can raise or lower the requested target; none is allowed to move the hard 60% receipt floor below 60%.

The second major risk is placement-context drift: any live route that omits `combo_row` or `cash_before`, or that bypasses `scripts/place_combo.py`, can avoid tier selection and receipt enforcement. Protected Picks state also needs a single-wave reconciliation so a `False`, missing, or derived value cannot silently change behavior.

## Verified rules

These rules are stated directly by the lane brief:

1. The absolute fill/fair floor is 0.60 and must not be relaxed.
2. Quote EV is a separate minimum of 1.05.
3. Under the owner tier, target fill/fair is 0.80 below 100x and 0.60 at 100x and above.
4. A caller-supplied floor below 0.60 sets `fill_fair_override=True` and emits BUG-059.
5. `under_target` requires `allow_under_target` and a reason.
6. Every live placement is required to route through `scripts/place_combo.py` with non-null `combo_row` and `cash_before`.
7. Protected Picks defaults must be reconciled explicitly every wave.

## Findings ranked by severity

| Rank | Severity | Finding / evidence | Hypothesis or verified fact | Proposed patch |
|---|---|---|---|---|
| 1 | Critical | Absolute-floor bypass | **Hypothesis:** `owner_requested`, `best_effort_fill`, caller override, or rounding can change an effective minimum to below 0.60. Only 0.599 is described explicitly as below the receipt floor. | Maintain `ABSOLUTE_MIN_FILL_FAIR=0.60` in an unoverrideable variable. Resolve a target separately and reject, or explicitly under-target only after 0.60 is met. |
| 2 | Critical | Bypass placement path | **Hypothesis:** ad-hoc placer scripts or alternate branches may call placement APIs without `combo_row`/`cash_before`, avoiding tier logic and receipt checks. | Fail closed with a shared placement guard; require a route allowlist, non-null context, and normalized receipt fields. Add a startup/CI route inventory check. |
| 3 | High | `under_target` not fail-closed | **Hypothesis:** code may accept `allow_under_target=True` even when the reason is missing or may treat a target exception as permission to cross 0.60. | Require both explicit allowance and non-empty reason. Permit it only as a target exception; never exempt the 0.60 receipt floor. Log structured `under_target` fields. |
| 4 | High | Protected Picks ambiguity | **Hypothesis:** explicit `False`, missing values, helper inference, and `*PROT` market tagging may disagree. | Add one canonical resolver. Reconcile wave input once, record `protected_picks_source`, and require all legs to be normalized before placement. Do not infer explicit `False` as an inferred default. |
| 5 | Medium | Floating-point/rounding bypass | **Hypothesis:** a 0.5996 value or rounded display value could be checked after rounding or as a string. | Parse decimals safely, compare canonical floats/decimals, and reject receipt values `< 0.60` before formatting or rounding. |
| 6 | Medium | LOW-fill mismatch to target multiple | **Hypothesis:** a "low" or far-below-target fill is accepted without receipt vs. tagged target enforcement. | Compute gap against both tagged target and absolute floor; reject or explicitly classify below-60%, under-target, and near-target outcomes separately. |

## Suspected bypass checklist

- Ad-hoc placers that import quote or provider APIs directly instead of `scripts/place_combo.py`.
- `fill_fair_override`, `owner_requested`, `best_effort_fill`, and `allow_under_target` branches.
- Caller floors that are set below `MIN_FILL_FAIR` but then reused instead of being capped at 0.60.
- Unit or display rounding that converts 0.599 to 0.60.
- Missing `combo_row` or `cash_before` that prevents owner-tier resolution.
- Requotes that exhaust at below 60% and log or return success as though the target exception was a placement approval.
- `protected_picks=False` on a `*PROT` market or inferred `True` on a non-`*PROT` market.
- Receipt field aliases or null values that pass truthy presence checks instead of numeric checks.

## Test matrix

| Case | Absolute floor | Owner/target behavior | Expected result |
|---|---:|---:|---|
| 0.599 | 0.60 | Any target | Reject receipt or under-floor |
| 0.600 | 0.60 | 100x+ | Accept at floor |
| 0.601 | 0.60 | 100x+ | Accept |
| 0.599, below 100x | 0.60 | 0.80 target | Reject absolute floor; under-target does not waive it |
| 0.600, below 100x | 0.60 | 0.80 target | Under-target only |
| 0.750, below 100x | 0.60 | 0.80 target | Under-target only |
| 0.800, below 100x | 0.60 | 0.80 target | Accept target |
| 0.801, below 100x | 0.60 | 0.80 target | Accept |
| Caller floor 0.40, `owner_requested=True` | 0.60 | 0.80 or 0.60 tier | Override logged; effective floor remains 0.60 |
| `best_effort_fill=True`, 0.599 | 0.60 | Target exception possible | Override does not waive receipt floor |
| `allow_under_target=True`, no reason | 0.60 | 0.80 or 0.60 tier | Reject |
| `allow_under_target=True`, reason present, 0.601 | 0.60 | Target 0.80 | Explicit under-target exception allowed if product policy permits |
| Missing `combo_row` | 0.60 | Unknown | Reject placement |
| Missing `cash_before` | 0.60 | Unknown | Reject placement |
| Protected row True | N/A | Explicit | Preserve True |
| Protected row absent, leg True | N/A | Inference | Infer True and record source |
| Protected row absent, `*PROT` market | N/A | Inference | Infer True and record source |
| Protected row explicit False | N/A | Explicit | Preserve False; do not silently infer from another leg |

## Proposed patch sketches

### 1. Separate hard floor from target

```python
ABSOLUTE_MIN_FILL_FAIR = 0.60

def resolve_floor(caller_floor=None, owner_tier_floor=None):
    caller_floor = caller_floor if caller_floor is not None else ABSOLUTE_MIN_FILL_FAIR
    override = caller_floor < ABSOLUTE_MIN_FILL_FAIR
    effective_target = max(
        ABSOLUTE_MIN_FILL_FAIR,
        caller_floor,
        owner_tier_floor or ABSOLUTE_MIN_FILL_FAIR,
    )
    return ABSOLUTE_MIN_FILL_FAIR, effective_target, override

def validate_receipt(receipt_fill_fair):
    if receipt_fill_fair is None:
        return False, "missing_receipt_fill_fair"
    if receipt_fill_fair < ABSOLUTE_MIN_FILL_FAIR:
        return False, "receipt_fill_fair_below_absolute_floor"
    return True, None
```

### 2. Placement guard

```python
def placement_guard(combo_row, cash_before, quote_ev, fill_fair):
    if combo_row is None:
        raise PlacementRejected("missing_combo_row")
    if cash_before is None:
        raise PlacementRejected("missing_cash_before")
    if quote_ev is None or quote_ev < 1.05:
        raise PlacementRejected("quote_ev_below_minimum")
    if fill_fair is None or fill_fair < 0.60:
        raise PlacementRejected("receipt_fill_fair_below_absolute_floor")
```

The owner tier should be derived inside this guard and logged, not supplied by a placement caller as an override.

### 3. Under-target

```python
def under_target_allowed(allow_under_target, reason):
    if not allow_under_target:
        return False
    if not isinstance(reason, str) or not reason.strip():
        return False
    return True
```

Enforce it after the absolute receipt check. Record `under_target` with target, fill/fair, allowance, and reason.

### 4. Protected Picks

```python
def resolve_protected_picks(row, legs):
    if "protected_picks" in row:
        return bool(row["protected_picks"]), "row"
    for leg in legs:
        if leg.get("protected_picks") is True:
            return True, "leg"
        if is_protected_pick_leg(leg):
            return True, "leg_helper"
        market = str(leg.get("market", ""))
        if "*PROT" in market:
            return True, "*PROT"
    return False, "default_false"
```

The implementation should reconcile and record this once per wave, not let each downstream caller independently infer it.

## Preregistered proposed test

**Sample boundary test, out of sample:** Run only the pure floor tests in `outputs/lane1_audit_tests.py` plus a maintainer-local integration fixture with non-overlapping in-sample and holdout receipt rows.

**Scoring:** Pass if all 0.599 cases reject the absolute floor, every 0.600/0.601 case satisfies the stated hard-floor comparison, caller and best-effort flags do not reduce the effective minimum below 0.60, under-target has a reason and allowance, missing placement context rejects, and explicit Protected Picks values win over inference.

**Out-of-sample status:** Not run because the placement implementation and holdout data are absent.

## What is verified vs. hypothesized

- **Verified:** the rules and snippets in the lane brief.
- **Hypothesized:** specific bypass branches, rounding implementation, ad-hoc scripts, and helper precedence. The repository snapshot does not contain the implementation needed to prove or disprove them.
- **Not verified:** route inventory, full `place_combo.py` behavior, current receipt data, live branches, and Protected Picks wave reconciliation.

## Recommended next steps

1. Add a maintainer-local copy or review window for `scripts/place_combo.py` and placement entry points.
2. Inventory direct placement API calls and classify each as routed or suspected bypass.
3. Run the pure unit tests, then add integration tests around receipt parsing and placement guard behavior.
4. Add structured logging for target, absolute floor, override, under-target, and Protected Picks source.
5. Before merge, explicitly preregister the holdout set and require no receipt below 0.60.

