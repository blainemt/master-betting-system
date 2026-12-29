"""BP-79: unmodeled receipts must not enter model calibration; BP-64 overrides are audited."""
import copy
import json

import pytest

from research.live_snipe import preplacement_gate as g
from scripts import place_combo as pc
from tests.test_preplacement_gate import good_receipt, has

MODEL_FIELDS = ("model_p", "p_cal", "cal_p", "model_floor")


def modeled_receipt(**kw):
    r = good_receipt(ticker="KXMVE-TEST", order_id="order-bp79")
    for leg in r["legs"]:
        leg.update(p_cal=leg["model_p"], cal_p=leg["model_p"], model_floor=0.80)
    r.update(kw)
    return r


def unmodeled_receipt(flag="has_model", echoed=False):
    r = modeled_receipt(owner_requested=True, blaine_request_id="test-owner")
    r["model_floor"] = 0.80 if echoed else None
    r["cal_joint"] = 0.02 if echoed else None
    for leg in r["legs"]:
        if flag == "has_model":
            leg["has_model"] = False
        elif flag == "unmodeled":
            leg["unmodeled"] = True
        for f in MODEL_FIELDS:
            leg[f] = leg["side_ask"] if echoed else None
    return r


def build(r, legs=None, **kw):
    return pc.build_combo_fill_row(
        r, legs=r["legs"] if legs is None else legs,
        ticket_id=r["ticket_id"], placer="tests/bp79", **kw)


@pytest.mark.parametrize("flag", ["has_model", "unmodeled", "owner_requested"])
def test_unmodeled_null_receipt_passes(flag):
    r = unmodeled_receipt(flag)
    res = g.validate_receipt_schema(r)
    assert res.allowed, res.reasons


@pytest.mark.parametrize("flag", ["has_model", "unmodeled"])
def test_build_and_append_strip_market_values(tmp_path, flag):
    r = unmodeled_receipt(flag, echoed=True)
    r["legs"][0]["model_p_cal"] = r["legs"][0]["side_ask"]
    original = copy.deepcopy(r)
    built = build(r, owner_requested=True)
    out = tmp_path / "combos.jsonl"
    pc.append_combo_row(built, path=out)
    pc.append_combo_row(r, path=out)
    for row in [built] + [json.loads(line) for line in out.read_text().splitlines()]:
        assert row["has_model"] is False
        assert row["model_floor"] is None
        assert row["cal_joint"] is None
        for leg, before in zip(row["legs"], original["legs"]):
            assert leg["has_model"] is False
            assert all(leg[f] is None for f in MODEL_FIELDS)
            assert leg["side_ask"] == before["side_ask"]
        res = g.validate_receipt_schema(row)
        assert res.allowed, res.reasons
    assert built["legs"][0]["model_p_cal"] is None
    assert r == original


@pytest.mark.parametrize("source", ["kalshi_mid_market_implied", "live_market_price"])
def test_market_source_without_flag_is_unmodeled(source):
    r = unmodeled_receipt("owner_requested", echoed=True)
    for leg in r["legs"]:
        leg["model_source"] = source
    assert not g.validate_receipt_schema(r).allowed
    cleaned = pc.sanitize_receipt_logging(r)
    assert all(leg["has_model"] is False and leg["model_p"] is None for leg in cleaned["legs"])
    res = g.validate_receipt_schema(cleaned)
    assert res.allowed, res.reasons


@pytest.mark.parametrize("field", MODEL_FIELDS)
def test_unmodeled_numeric_market_value_rejected(field):
    r = unmodeled_receipt()
    r["legs"][0][field] = r["legs"][0]["side_ask"]
    res = g.validate_receipt_schema(r)
    assert not res.allowed
    assert has(res, f"unmodeled_leg_has_model_value:{field}")


def test_unmodeled_ticket_level_values_rejected():
    r = unmodeled_receipt()
    r["model_floor"] = 0.8
    assert has(g.validate_receipt_schema(r), "unmodeled_receipt_has_model_value:model_floor")
    r = unmodeled_receipt()
    r["cal_joint"] = 0.1
    assert has(g.validate_receipt_schema(r), "unmodeled_receipt_has_model_value:cal_joint")


@pytest.mark.parametrize("flag", [True, None])
@pytest.mark.parametrize("field", MODEL_FIELDS)
def test_modeled_leg_requires_numeric_model_fields(flag, field):
    r = modeled_receipt()
    if flag is not None:
        r["legs"][0]["has_model"] = flag
    assert g.validate_receipt_schema(r).allowed
    r["legs"][0][field] = None
    if field in ("p_cal", "cal_p"):
        r["legs"][0].update(p_cal=None, cal_p=None)
    assert not g.validate_receipt_schema(r).allowed


def test_modeled_ticket_requires_numeric_floor():
    r = modeled_receipt(model_floor=None)
    assert has(g.validate_receipt_schema(r), "missing_top_field:model_floor")
    r["model_floor"] = "invalid"
    assert not g.validate_receipt_schema(r).allowed


def test_owner_requested_modeled_values_preserved_in_mixed_ticket():
    r = modeled_receipt(owner_requested=True)
    r["legs"][0]["has_model"] = False
    cleaned = build(r)
    assert cleaned["legs"][0]["model_p"] is None
    assert cleaned["legs"][1]["model_p"] == r["legs"][1]["model_p"]
    assert cleaned["legs"][1]["p_cal"] == r["legs"][1]["p_cal"]
    assert cleaned["model_floor"] == 0.8
    assert cleaned["cal_joint"] is None
    res = g.validate_receipt_schema(cleaned)
    assert res.allowed, res.reasons

    modeled = modeled_receipt(owner_requested=True)
    assert build(modeled)["legs"][0]["model_p"] == modeled["legs"][0]["model_p"]
    modeled["legs"][0].update(has_model=True, model_p=None)
    assert not g.validate_receipt_schema(modeled).allowed


def test_placed_leg_unmodeled_marker_propagates():
    r = modeled_receipt()
    placed = copy.deepcopy(r["legs"])
    placed[0]["has_model"] = False
    cleaned = build(r, legs=placed)
    assert cleaned["legs"][0]["has_model"] is False
    assert all(cleaned["legs"][0][f] is None for f in MODEL_FIELDS)


LOW_RATIOS = [
    {"fill_over_fair": 0.3639},
    {"fill_to_fair": 0.3639},
    {"fill_multiple": 20.0},
    {"min_target_ratio": 0.30},
    {"under_target_override": True},
]


@pytest.mark.parametrize("low", LOW_RATIOS)
def test_bp64_override_logging_and_validation(tmp_path, low):
    r = modeled_receipt(**low)
    res = g.validate_receipt_schema(r)
    assert not res.allowed
    assert has(res, "under_target_requires_allow_under_target")
    assert has(res, "under_target_requires_override_reason")

    built = build(r, override_reason="Blaine approved this fill")
    assert built["allow_under_target"] is True
    assert built["allow_under_target_reason"] == "Blaine approved this fill"
    res = g.validate_receipt_schema(built)
    assert res.allowed, res.reasons

    for changes in (
        {"allow_under_target": False},
        {"allow_under_target": None},
        {"allow_under_target_reason": "   "},
    ):
        bad = dict(built, **changes)
        assert not g.validate_receipt_schema(bad).allowed

    out = tmp_path / "combos.jsonl"
    with pytest.raises(pc.ComboRowRefusal):
        pc.append_combo_row(r, path=out, ledger_path=tmp_path / "refusals.jsonl")
    assert not out.exists()


def test_bp64_legacy_reason_alias_and_owner_logging():
    r = modeled_receipt(fill_over_fair=0.36, allow_under_target=True,
                        under_target_override_reason="Explicit owner override")
    assert g.validate_receipt_schema(r).allowed
    owner = modeled_receipt(fill_over_fair=0.36, owner_requested=True, blaine_request_id="t2970u")
    built = build(owner)
    assert built["allow_under_target"] is True
    assert "t2970u" in built["allow_under_target_reason"]
    assert g.validate_receipt_schema(built).allowed


def test_bp64_exact_half_does_not_require_override():
    r = modeled_receipt(fill_over_fair=0.50, fill_to_fair=0.50, fill_multiple=25.0)
    built = build(r)
    assert "allow_under_target" not in built
    res = g.validate_receipt_schema(built)
    assert res.allowed, res.reasons


def test_bp64_live_override_writes_audit_fields(tmp_path):
    from tests.test_place_combo_bp59_logging import _bp64_run

    res, out = _bp64_run(
        tmp_path, 33, 187.0, 1000, allow_under_target=True,
        under_target_override_reason="Blaine approved lower multiple",
        live=True, dry_run=False, receipt_schema_gate=False)
    assert res.placed is True, (res.reasons, res.notes)
    row = json.loads(out.read_text().splitlines()[0])
    assert row["allow_under_target"] is True
    assert row["allow_under_target_reason"] == "Blaine approved lower multiple"
    assert row["under_target_override_reason"] == "Blaine approved lower multiple"
