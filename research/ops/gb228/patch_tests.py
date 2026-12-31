from pathlib import Path
p = Path('tests/test_preplacement_gate.py')
s = p.read_text()
def sub(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (old[:70], c)
    s = s.replace(old, new)

sub('''def leg(ticker, side="no", ask=0.88, mp=0.90, **kw):''', '''# GB-228 (N-20261230-08): pin Blaine's stake schedule so these tests do not depend on the
# wall-clock date. Current rule (Dec 30 2026 8:31 PM PT): $5 per ticket from Dec 31 2026 PT.
CURRENT_STAKE = 5.0


@pytest.fixture(autouse=True)
def _pin_stake_schedule(monkeypatch):
    import research.bankroll.stake_schedule as ss
    monkeypatch.setattr(ss, "default_stake", lambda *a, **k: CURRENT_STAKE)
    yield


def leg(ticker, side="no", ask=0.88, mp=0.90, **kw):''')

sub('''def test_stake_above_one_rejected():
    r = g.validate_pregame_ticket(good_ticket(stake=1.45, cash_before=6.0))
    assert not r.allowed and has(r, "stake_above_cap")


def test_stake_exactly_one_ok():
    r = g.validate_pregame_ticket(good_ticket(stake=1.00, cash_before=6.0))
    assert r.allowed, r.reasons


def test_stake_override_requires_blaine_request_id():
    r = g.validate_pregame_ticket(good_ticket(stake=1.45, cash_before=6.0), max_stake=1.5)
    assert not r.allowed and has(r, "max_stake_override_requires_blaine_request_id")
    assert has(r, "stake_above_cap")


def test_stake_override_with_blaine_request_id_ok():
    r = g.validate_pregame_ticket(good_ticket(stake=1.45, cash_before=6.0), max_stake=1.5,
                                  blaine_request_id="t2607u")
    assert r.allowed, r.reasons
''', '''def test_stake_above_scheduled_cap_rejected():
    r = g.validate_pregame_ticket(good_ticket(stake=CURRENT_STAKE + 0.45, cash_before=20.0))
    assert not r.allowed and has(r, "stake_above_cap")


def test_stake_exactly_scheduled_cap_ok():
    r = g.validate_pregame_ticket(good_ticket(stake=CURRENT_STAKE, cash_before=20.0))
    assert r.allowed, r.reasons
    assert r.metrics["effective_max_stake"] == pytest.approx(CURRENT_STAKE)


def test_old_one_dollar_stake_still_ok():
    r = g.validate_pregame_ticket(good_ticket(stake=1.00, cash_before=6.0))
    assert r.allowed, r.reasons


@pytest.mark.parametrize("scheduled", [2.50, 5.0, 10.0])
def test_stake_cap_follows_schedule(monkeypatch, scheduled):
    import research.bankroll.stake_schedule as ss
    monkeypatch.setattr(ss, "default_stake", lambda *a, **k: scheduled)
    ok = g.validate_pregame_ticket(good_ticket(stake=scheduled, cash_before=scheduled + 20))
    assert ok.allowed, ok.reasons
    bad = g.validate_pregame_ticket(good_ticket(stake=scheduled + 0.5, cash_before=scheduled + 20))
    assert not bad.allowed and has(bad, "stake_above_cap")


def test_stake_override_requires_blaine_request_id():
    r = g.validate_pregame_ticket(good_ticket(stake=CURRENT_STAKE + 0.45, cash_before=20.0),
                                  max_stake=CURRENT_STAKE + 0.5)
    assert not r.allowed and has(r, "max_stake_override_requires_blaine_request_id")
    assert has(r, "stake_above_cap")


def test_stake_override_with_blaine_request_id_ok():
    r = g.validate_pregame_ticket(good_ticket(stake=CURRENT_STAKE + 0.45, cash_before=20.0),
                                  max_stake=CURRENT_STAKE + 0.5, blaine_request_id="t2607u")
    assert r.allowed, r.reasons
''')

sub('''def test_live_over_10_legs_low_fill_rejected():
    r = g.validate_pregame_ticket(good_ticket(legs=live_legs(12), live=True, fill_to_fair=0.60))
    assert not r.allowed and has(r, "live_combo_over_10_legs")
''', '''def test_live_over_10_legs_low_fill_is_best_available_not_refused():
    # GB-214: fill at the best available RFQ quote; there is no fill/fair floor any more.
    # The live >10-leg rule still needs a recorded fill ratio (see the no-fill test above).
    r = g.validate_pregame_ticket(good_ticket(legs=live_legs(12), live=True, fill_to_fair=0.60))
    assert r.allowed, r.reasons
    assert not has(r, "fill_to_fair_below_floor")
''')

sub('''def test_rfq_fill_to_fair_below_085_rejected():
    legs, posted, q, _ = rfq_setup(0.80)
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted)
    assert not r.allowed and has(r, "fill_to_fair_below_floor")
    # both EVs still reported on refusal
    assert r.metrics["cal_ev"] is not None and r.metrics["ask_ev"] is not None
''', '''def test_rfq_low_fill_refused_only_when_cal_joint_not_above_price_paid():
    # Current rule: the calibrated joint probability must exceed the price paid; a below-fair
    # fill is otherwise accepted (best available RFQ). 0.80 fill/fair here pays 0.749 per $1
    # of payout against a 0.678 calibrated joint -> refused, with no fill/fair floor reason.
    legs, posted, q, _ = rfq_setup(0.80)
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted)
    assert not r.allowed and has(r, "cal_joint_not_above_price_paid")
    assert not has(r, "fill_to_fair_below_floor")
    # both EVs still reported on refusal
    assert r.metrics["cal_ev"] is not None and r.metrics["ask_ev"] is not None


def test_rfq_low_fill_accepted_when_cal_joint_above_price_paid():
    legs, posted, q, _ = rfq_setup(0.80)
    filled = 0.80 * posted
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted, cal_joint=1.10 / filled)
    assert r.allowed, r.reasons
''')

sub('''def test_rfq_live_over_10_needs_075_but_085_floor_dominates():
    legs, posted, q, _ = rfq_setup(0.70)
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted, live=True, n_legs=12)
    assert not r.allowed
    assert has(r, "fill_to_fair_below_floor") and has(r, "live_combo_over_10_legs")
''', '''def test_rfq_live_over_10_low_fill_refused_by_cal_joint_rule():
    legs, posted, q, _ = rfq_setup(0.70)
    r = g.validate_rfq_quote(q, legs=legs, posted_mult=posted, live=True, n_legs=12)
    assert not r.allowed
    assert has(r, "cal_joint_not_above_price_paid")
    assert not has(r, "fill_to_fair_below_floor")
''')

sub('''def test_receipt_stake_above_one_flagged():
    r = g.validate_receipt_schema(good_receipt(allin=1.49))
    assert not r.allowed and has(r, "receipt_stake_above_1")
    r = g.validate_receipt_schema(good_receipt(allin=1.49, blaine_request_id="t1234u"))
    assert r.allowed, r.reasons
''', '''def test_receipt_stake_above_scheduled_cap_flagged():
    r = g.validate_receipt_schema(good_receipt(allin=CURRENT_STAKE + 0.49, balance_after=20.0))
    assert not r.allowed and has(r, "receipt_stake_above_1")
    r = g.validate_receipt_schema(good_receipt(allin=CURRENT_STAKE + 0.49, balance_after=20.0,
                                               blaine_request_id="t1234u"))
    assert r.allowed, r.reasons
    ok = g.validate_receipt_schema(good_receipt(allin=CURRENT_STAKE, balance_after=20.0))
    assert not has(ok, "receipt_stake_above_1"), ok.reasons
''')

sub('''    t = good_ticket(posted_mult=posted, stake=1.4)
    r = g.validate_all(t, quote=q, receipt=good_receipt(model_floor=None))
    assert not r.allowed
    assert has(r, "stake_above_cap") and has(r, "fill_to_fair_below_floor")''', '''    t = good_ticket(posted_mult=posted, stake=CURRENT_STAKE + 0.4, cash_before=20.0)
    r = g.validate_all(t, quote=q, receipt=good_receipt(model_floor=None))
    assert not r.allowed
    assert has(r, "stake_above_cap") and has(r, "cal_joint_not_above_price_paid")''')

sub('''    r = g.validate_pregame_ticket(good_ticket(stake=2.0, cash_before=9))
    with pytest.raises(g.PreplacementGateRefusal):''', '''    r = g.validate_pregame_ticket(good_ticket(stake=CURRENT_STAKE + 1.0, cash_before=20))
    with pytest.raises(g.PreplacementGateRefusal):''')

sub('''                ledger_path=tmp_path / "ref.jsonl", cash_before=5.0)''', '''                ledger_path=tmp_path / "ref.jsonl", cash_before=20.0)''')

sub('''def test_place_combo_refuses_stake_above_one_without_request_id(tmp_path):
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, stake=1.45, cash_before=6.0)
    assert r.allowed is False
    assert any("stake_above_cap" in x for x in r.reasons)


def test_place_combo_stake_above_one_needs_request_id_even_with_higher_cap(tmp_path):
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, stake=1.45, cash_before=6.0, max_stake=1.5)
    assert r.allowed is False
    assert any("blaine_request_id" in x for x in r.reasons)
    ok = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, stake=1.45, cash_before=6.0, max_stake=1.5,
             blaine_request_id="t9999u")
    assert ok.allowed is True, ok.reasons


def test_place_combo_refuses_target_cost_above_one_dollar(tmp_path):
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, target_cost_centi_cents=15000, cash_before=6.0)
    assert r.allowed is False and any("stake_above_cap" in x for x in r.reasons)''', '''def test_place_combo_refuses_stake_above_scheduled_cap_without_request_id(tmp_path):
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, stake=CURRENT_STAKE + 0.45, cash_before=20.0)
    assert r.allowed is False
    assert any("stake_above_cap" in x for x in r.reasons)


def test_place_combo_stake_above_cap_needs_request_id_even_with_higher_cap(tmp_path):
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, stake=CURRENT_STAKE + 0.45, cash_before=20.0,
            max_stake=CURRENT_STAKE + 0.5)
    assert r.allowed is False
    assert any("blaine_request_id" in x for x in r.reasons)
    ok = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, stake=CURRENT_STAKE + 0.45, cash_before=20.0,
             max_stake=CURRENT_STAKE + 0.5, blaine_request_id="t9999u")
    assert ok.allowed is True, ok.reasons


def test_place_combo_refuses_target_cost_above_scheduled_cap(tmp_path):
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path,
            target_cost_centi_cents=int((CURRENT_STAKE + 0.5) * 10000), cash_before=20.0)
    assert r.allowed is False and any("stake_above_cap" in x for x in r.reasons)''')

sub('''def test_place_combo_refuses_low_fill_to_fair_quote(tmp_path):
    # 70% of posted: passes the old 40% cut, fails the 0.85 fill/fair floor.
    posted = 1 / 0.64
    yes = 1 / (0.70 * posted)
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, quote=_pc_quote(yes=yes, contracts=3.0))
    assert r.allowed is False
    assert any("fill" in x and "fair" in x for x in r.reasons), r.reasons''', '''def test_place_combo_refuses_low_fill_quote_when_cal_joint_not_above_price(tmp_path):
    # 70% of posted: the price paid per $1 of payout exceeds the calibrated joint probability,
    # so the current cal-joint-above-price rule refuses it (no separate fill/fair floor).
    posted = 1 / 0.64
    yes = 1 / (0.70 * posted)
    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, quote=_pc_quote(yes=yes, contracts=3.0))
    assert r.allowed is False
    assert any("cal_joint_not_above_price_paid" in x for x in r.reasons), r.reasons''')
p.write_text(s)
print('ok')
