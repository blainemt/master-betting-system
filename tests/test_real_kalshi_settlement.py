from models.real_kalshi import official_payout


def test_scalar_payout_uses_recorded_quantity():
    entry = dict(market_ticker='combo', contracts=12.34)
    market = dict(ticker='combo', status='finalized', result='scalar', settlement_value_dollars='0.9000')
    assert official_payout(entry, market) == 11.106
    assert official_payout(entry, dict(market, ticker='other')) is None
    assert official_payout(entry, dict(market, status='active')) is None


def test_missing_or_invalid_scalar_evidence_abstains():
    entry = dict(market_ticker='combo', contracts=12)
    market = dict(ticker='combo', status='settled', result='scalar')
    for value in (None, 'NaN', 'Infinity', '-0.1', '1.1'):
        assert official_payout(entry, dict(market, settlement_value_dollars=value)) is None
    assert official_payout(dict(entry, contracts=None), dict(market, settlement_value_dollars='.9')) is None


def test_binary_venue_result_overrides_box_inference():
    entry = dict(market_ticker='combo', contracts=12.34)
    market = dict(ticker='combo', status='finalized')
    assert official_payout(entry, dict(market, result='no')) == 0
    assert official_payout(entry, dict(market, result='yes')) == 12.34


def test_report_persists_scalar_payout_without_changing_leg(tmp_path, monkeypatch):
    import json
    import sqlite3
    from types import SimpleNamespace
    import edge_log
    from models import real_kalshi
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    edge_log.init(c)
    c.execute("INSERT INTO pick_log(leg_key,ticket_key,venue,result) VALUES('leg','real:kalshi:receipt','Kalshi','void, check venue rule')")
    ident = c.execute('SELECT id FROM pick_log').fetchone()[0]
    entry = dict(id='receipt',tag='real:kalshi',market_ticker='combo',contracts=12.34,max_payout=12.34)
    c.execute('INSERT INTO ticket_log(venue,mode,legs_ids_json,legs_keys_json,rules_json,stake) VALUES(?,?,?,?,?,?)',
              ('Kalshi',real_kalshi.MODE,json.dumps([ident]),json.dumps(['leg']),json.dumps(entry),2))
    monkeypatch.setattr(real_kalshi,'cached_settlement',lambda e: dict(ticker='combo',status='finalized',result='scalar',settlement_value_dollars='.9'))
    result=real_kalshi.report(SimpleNamespace(db=lambda:c),tmp_path)
    assert result[0]['status']=='settled_scalar'
    assert result[0]['payout']==11.106
    assert tuple(c.execute('SELECT result,payout FROM ticket_log').fetchone())==('profit',11.106)
    assert c.execute('SELECT result FROM pick_log').fetchone()[0]=='void, check venue rule'


def test_report_requires_official_settlement_even_with_box_loss(tmp_path, monkeypatch):
    import json
    import sqlite3
    from types import SimpleNamespace
    import edge_log
    from models import real_kalshi
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    edge_log.init(c)
    c.execute("INSERT INTO pick_log(leg_key,ticket_key,venue,result) VALUES('leg','real:kalshi:receipt','Kalshi','loss')")
    ident = c.execute('SELECT id FROM pick_log').fetchone()[0]
    entry = dict(id='receipt',tag='real:kalshi',market_ticker='combo',contracts=12,max_payout=12)
    c.execute('INSERT INTO ticket_log(venue,mode,legs_ids_json,legs_keys_json,rules_json,stake,result,payout) VALUES(?,?,?,?,?,?,?,?)',
              ('Kalshi',real_kalshi.MODE,json.dumps([ident]),json.dumps(['leg']),json.dumps(entry),2,'loss',0))
    monkeypatch.setattr(real_kalshi,'cached_settlement',lambda e: {})
    result = real_kalshi.report(SimpleNamespace(db=lambda:c),tmp_path)
    assert result[0]['status'] == 'pending'
    assert result[0]['leg_status'] == 'lost'
    assert result[0]['payout'] is None
    assert tuple(c.execute('SELECT result,payout FROM ticket_log').fetchone()) == (None,None)
