from research.leg_veto import live_rules as lr

CFG = dict(lr.DEFAULTS, ncaab_total_yes_reprice=True, winners_curse_penalty=True)  # rule logic still tested; live defaults are off (shadow)


def test_prot_twin_and_prop_detection():
    assert lr.prot_twin("KXNBAREB-26DEC31LALBOS-LALAJAMES23-4") == "KXNBAREBPROT-26DEC31LALBOS-LALAJAMES23-4"
    assert lr.prot_twin("KXNBAREBPROT-26DEC31LALBOS-LALAJAMES23-4") is None
    assert lr.is_player_prop_series("KXNBAPTS")
    assert lr.is_player_prop_series("KXNFLRSHYDS")
    assert not lr.is_player_prop_series("KXNBATEAMTOTAL")
    assert not lr.is_player_prop_series("KXNCAAMBTOTAL")


def test_route_rewrites_only_when_twin_protected():
    legs = [
        {"ticker": "KXNBAREB-26DEC31LALBOS-LALAJAMES23-4", "side": "yes"},
        {"ticker": "KXNBAPTS-26DEC31LALBOS-LALAJAMES23-15", "side": "yes"},
        {"ticker": "KXNBASPREAD-26DEC31LALBOS-LAL5", "side": "no"},
    ]
    markets = {"KXNBAREBPROT-26DEC31LALBOS-LALAJAMES23-4": {"rules_secondary": "A player designated as protected ..."}}
    out, sm = lr.route_yes_props_to_prot(legs, markets, fetch=None, cfg=CFG)
    assert out[0]["ticker"] == "KXNBAREBPROT-26DEC31LALBOS-LALAJAMES23-4"
    assert out[0]["routed_from_ticker"] == "KXNBAREB-26DEC31LALBOS-LALAJAMES23-4"
    assert out[1]["ticker"] == "KXNBAPTS-26DEC31LALBOS-LALAJAMES23-15"  # twin missing: unchanged, not dropped
    assert out[2]["ticker"] == "KXNBASPREAD-26DEC31LALBOS-LAL5"
    assert sm["routed"] == 1 and sm["twin_missing"] == 1 and len(out) == 3
    assert legs[0]["ticker"] == "KXNBAREB-26DEC31LALBOS-LALAJAMES23-4"  # input not mutated


def test_r1_ncaab_total_yes_logit_shift():
    leg = {"ticker": "KXNCAAMBTOTAL-26DEC31LTCCAR-155", "side": "yes", "model_p": 0.90, "side_ask": 0.89}
    info = lr.reprice_leg(leg, CFG)
    assert info["adjustments"] == ["R1_ncaab_total_yes"]
    assert 0.78 < info["model_p_after"] < 0.79
    no = lr.reprice_leg(dict(leg, side="no"), CFG)
    assert no["adjustments"] == []


def test_r4_winners_curse_only_above_5pp():
    small = lr.reprice_leg({"ticker": "KXNBASPREAD-26DEC31X-Y5", "side": "no", "model_p": 0.90, "side_ask": 0.86}, CFG)
    assert small["adjustments"] == [] and small["model_p_after"] == 0.90
    big = lr.reprice_leg({"ticker": "KXNBASPREAD-26DEC31X-Y5", "side": "no", "model_p": 0.94, "side_ask": 0.86}, CFG)
    assert big["adjustments"] == ["R4_winners_curse"]
    assert abs(big["model_p_after"] - (0.94 - 0.7576 * 0.08)) < 1e-4
    assert big["model_p_after"] > 0.86  # stays our model, shrunk toward but not to the ask


def test_apply_drops_only_when_adjusted_fails_floor_or_ask():
    legs = [
        {"ticker": "KXNBASPREAD-26DEC31X-Y5", "side": "no", "model_p": 0.94, "side_ask": 0.86,
         "model_gate": {"ok": True, "model_p": 0.94}},
        {"ticker": "KXNBASPREAD-26DEC31Z-Y5", "side": "no", "model_p": 0.90, "side_ask": 0.88},
    ]
    kept, dropped, sm = lr.apply_live_repricing(legs, floor=0.85, cfg=dict(CFG, shadow_log=False))
    assert len(kept) + len(dropped) == 2
    assert kept[-1]["model_p"] == 0.90
    if dropped:
        assert dropped[0]["stage"] == "gb219_live_rules"


def test_disabled_is_noop():
    legs = [{"ticker": "KXNCAAMBTOTAL-26DEC31LTCCAR-155", "side": "yes", "model_p": 0.90, "side_ask": 0.80}]
    kept, dropped, sm = lr.apply_live_repricing(legs, cfg=dict(CFG, enabled=False))
    assert kept == legs and dropped == []


def test_live_defaults_r1_r4_off_r7_on():
    assert lr.DEFAULTS['ncaab_total_yes_reprice'] is False
    assert lr.DEFAULTS['winners_curse_penalty'] is False
    assert lr.DEFAULTS['route_yes_props_to_prot'] is True
    cfg = lr.load_config()
    assert cfg['ncaab_total_yes_reprice'] is False and cfg['winners_curse_penalty'] is False
