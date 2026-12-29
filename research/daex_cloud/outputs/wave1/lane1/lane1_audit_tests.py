import unittest


ABSOLUTE_MIN_FILL_FAIR = 0.60
OWNER_FILL_FAIR_MIN_UNDER_100X = 0.80
OWNER_FILL_FAIR_MIN_100X_PLUS = ABSOLUTE_MIN_FILL_FAIR


def resolve_owner_floor(cash_before):
    if cash_before is None:
        return None
    return (
        OWNER_FILL_FAIR_MIN_UNDER_100X
        if cash_before < 100
        else OWNER_FILL_FAIR_MIN_100X_PLUS
    )


def resolve_fill_fair_floor(caller_floor=None, cash_before=None):
    owner_floor = resolve_owner_floor(cash_before)
    caller_floor = (
        ABSOLUTE_MIN_FILL_FAIR
        if caller_floor is None
        else caller_floor
    )
    fill_fair_override = caller_floor < ABSOLUTE_MIN_FILL_FAIR
    effective_floor = max(
        ABSOLUTE_MIN_FILL_FAIR,
        caller_floor,
        owner_floor or ABSOLUTE_MIN_FILL_FAIR,
    )
    return effective_floor, fill_fair_override


def validate_receipt(fill_fair):
    if fill_fair is None:
        return False, "missing_receipt_fill_fair"
    if fill_fair < ABSOLUTE_MIN_FILL_FAIR:
        return False, "receipt_fill_fair_below_absolute_floor"
    return True, None


def under_target_allowed(allow_under_target, reason):
    return bool(
        allow_under_target
        and isinstance(reason, str)
        and reason.strip()
    )


def placement_guard(combo_row, cash_before, quote_ev, fill_fair):
    if combo_row is None:
        return False, "missing_combo_row"
    if cash_before is None:
        return False, "missing_cash_before"
    if quote_ev is None or quote_ev < 1.05:
        return False, "quote_ev_below_minimum"
    return validate_receipt(fill_fair)


def is_protected_pick_leg(leg):
    market = str(leg.get("market", ""))
    return leg.get("protected_pick_leg") is True or "*PROT" in market


def apply_protected_picks_default(row, legs):
    if "protected_picks" in row:
        return bool(row["protected_picks"]), "row"
    for leg in legs:
        if leg.get("protected_picks") is True:
            return True, "leg"
        if is_protected_pick_leg(leg):
            return True, "leg_helper"
    return False, "default_false"


class Lane1FloorTests(unittest.TestCase):
    def test_absolute_floor_boundaries(self):
        cases = (
            (0.599, False),
            (0.600, True),
            (0.601, True),
        )
        for fill_fair, expected in cases:
            with self.subTest(fill_fair=fill_fair):
                accepted, reason = validate_receipt(fill_fair)
                self.assertEqual(accepted, expected)
                if not expected:
                    self.assertEqual(
                        reason,
                        "receipt_fill_fair_below_absolute_floor",
                    )

    def test_owner_tiers(self):
        self.assertEqual(resolve_owner_floor(99), 0.80)
        self.assertEqual(resolve_owner_floor(100), 0.60)
        self.assertEqual(resolve_owner_floor(1000), 0.60)

    def test_owner_and_best_effort_cannot_lower_absolute_floor(self):
        for kwargs in (
            {"caller_floor": 0.40, "cash_before": 99},
            {"caller_floor": 0.40, "cash_before": 100},
        ):
            effective, override = resolve_fill_fair_floor(**kwargs)
            self.assertTrue(override)
            self.assertGreaterEqual(effective, ABSOLUTE_MIN_FILL_FAIR)

    def test_effective_target_remains_tiered(self):
        effective, override = resolve_fill_fair_floor(
            caller_floor=0.60,
            cash_before=99,
        )
        self.assertFalse(override)
        self.assertEqual(effective, 0.80)

        effective, override = resolve_fill_fair_floor(
            caller_floor=0.60,
            cash_before=100,
        )
        self.assertFalse(override)
        self.assertEqual(effective, 0.60)

    def test_under_target_requires_allowance_and_reason(self):
        self.assertFalse(under_target_allowed(False, "requote exhausted"))
        self.assertFalse(under_target_allowed(True, ""))
        self.assertFalse(under_target_allowed(True, "   "))
        self.assertTrue(under_target_allowed(True, "requote exhausted"))

    def test_under_target_does_not_waive_absolute_floor(self):
        allowed = under_target_allowed(True, "requote exhausted")
        self.assertTrue(allowed)
        accepted, _ = validate_receipt(0.599)
        self.assertFalse(accepted)

    def test_missing_placement_context_rejects(self):
        self.assertFalse(placement_guard(None, 50, 1.10, 0.60)[0])
        self.assertFalse(placement_guard({"id": "row"}, None, 1.10, 0.60)[0])

    def test_quote_ev_and_receipt_must_pass(self):
        self.assertFalse(placement_guard({"id": "row"}, 50, 1.049, 0.60)[0])
        self.assertFalse(placement_guard({"id": "row"}, 50, 1.05, 0.599)[0])
        self.assertTrue(placement_guard({"id": "row"}, 50, 1.05, 0.60)[0])

    def test_explicit_protected_row_wins(self):
        legs = [
            {"market": "*PROT"},
            {"protected_picks": True},
        ]
        self.assertEqual(
            apply_protected_picks_default({"protected_picks": False}, legs),
            (False, "row"),
        )
        self.assertEqual(
            apply_protected_picks_default({"protected_picks": True}, legs),
            (True, "row"),
        )

    def test_missing_protected_row_infers_leg_or_prot_market(self):
        self.assertEqual(
            apply_protected_picks_default({}, [{"protected_picks": True}]),
            (True, "leg"),
        )
        self.assertEqual(
            apply_protected_picks_default({}, [{"market": "*PROT"}]),
            (True, "leg_helper"),
        )

    def test_missing_protected_row_defaults_false(self):
        self.assertEqual(
            apply_protected_picks_default({}, [{"market": "NBA-MARKET"}]),
            (False, "default_false"),
        )


if __name__ == "__main__":
    unittest.main()
