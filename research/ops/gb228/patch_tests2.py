from pathlib import Path
p = Path('tests/test_preplacement_gate.py')
s = p.read_text()
def sub(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (old[:70], c)
    s = s.replace(old, new)
sub('''def _pc_quote(yes=0.64, contracts=8.0, rfq="rfq-ours"):''', '''def _pc_prot_legs():
    # *PROT is mandatory for YES player props (prebet audit BLOCK otherwise); use protected
    # tickers where a test needs the ticket to reach the stake / RFQ price checks.
    return [_pc_leg(i, ticker=f"KXNBAPTSPROT-26DEC23G{i}H{i}-P{i}-10", protected=True) for i in (1, 2)]


def _pc_quote(yes=0.64, contracts=8.0, rfq="rfq-ours"):''')
sub('''    ok = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, stake=CURRENT_STAKE + 0.45, cash_before=20.0,
             max_stake=CURRENT_STAKE + 0.5, blaine_request_id="t9999u")''', '''    ok = _pc(_pc_prot_legs(), tmp_path, stake=CURRENT_STAKE + 0.45, cash_before=20.0,
             max_stake=CURRENT_STAKE + 0.5, blaine_request_id="t9999u")''')
sub('''    r = _pc([_pc_leg(1), _pc_leg(2)], tmp_path, quote=_pc_quote(yes=yes, contracts=3.0))
    assert r.allowed is False
    assert any("cal_joint_not_above_price_paid" in x for x in r.reasons), r.reasons''', '''    r = _pc(_pc_prot_legs(), tmp_path, quote=_pc_quote(yes=yes, contracts=3.0))
    assert r.allowed is False
    assert any("cal_joint_not_above_price_paid" in x for x in r.reasons), r.reasons''')
p.write_text(s)
print('ok')
