import copy
import json
import sqlite3
from types import SimpleNamespace

import edge_log
from models.real_kalshi import MODE, report, superseded_receipts


def test_full_ticker_correction_supersedes_matching_prefix_receipt_only():
    original = dict(id='fill-prefix', market_ticker='event', placed_at='2026-11-03T04:41:17Z',
                    stake=2.61, contracts=108.94, legs=[dict(ticker='leg')], source='receipt.json')
    corrected = dict(original, id='full', market_ticker='event-contract', supersedes_receipt='fill-prefix')
    assert superseded_receipts([original, corrected]) == {'fill-prefix'}
    assert not superseded_receipts([original, dict(corrected, stake=2.62)])
    assert not superseded_receipts([original, dict(corrected, market_ticker='other-contract')])
    assert not superseded_receipts([original, corrected, dict(corrected, id='ambiguous')])


def receipts():
    legs = [dict(who='Player', strike='3+ goals', ticker='contract')]
    receipt = dict(id='provisional', rfq_id='rfq', market_ticker='market', stake=2.3077,
                   legs=legs, fill=dict(executed_ts='2026-10-29T00:33:02Z', quote_id='quote',
                   position_fp=1923.07, exposure_dollars=2.307684,
                   fees_paid_dollars=.161416, balance_after='7.6618'))
    confirmed = dict(id='confirmed', rfq_id='rfq', market_ticker='market', stake=2.307684,
                     legs=legs, fill_id='fill', order_id='order', quote_id='quote',
                     executed_ts='2026-10-29T00:33:02Z', contracts=1923.07,
                     fees=.161416, balance_after='7.6618', max_payout=1923.07)
    return receipt, confirmed


def test_receipt_requires_execution_evidence():
    provisional, confirmed = receipts()
    assert superseded_receipts([provisional, confirmed]) == {'provisional'}
    for key, value in [('executed_ts', 'later'), ('contracts', 1900), ('stake', 3),
                       ('fees', .2), ('legs', []), ('quote_id', 'other'),
                       ('rfq_id', 'other'), ('market_ticker', 'other'),
                       ('balance_after', '5'), ('fill_id', None)]:
        assert not superseded_receipts([provisional, dict(confirmed, **{key: value})])
    other_fill = dict(confirmed, id='second', fill_id='second-fill')
    assert not superseded_receipts([provisional, confirmed, other_fill])
    actual_fill = copy.deepcopy(provisional)
    actual_fill['fill_id'] = 'independent-fill'
    assert not superseded_receipts([actual_fill, confirmed])


def test_report_supersedes_only_duplicate_and_recomputes_profit(tmp_path, monkeypatch):
    from models import real_kalshi
    monkeypatch.setattr(real_kalshi, 'cached_settlement',
                        lambda e: dict(ticker=e['market_ticker'], status='finalized', result='no'))
    c = sqlite3.connect(':memory:')
    c.row_factory = sqlite3.Row
    edge_log.init(c)
    provisional, confirmed = receipts()
    unrelated = dict(confirmed, id='unrelated', fill_id='another', executed_ts='later')
    for entry in [provisional, confirmed, unrelated]:
        leg_id = c.execute("INSERT INTO pick_log(result,actual) VALUES('loss',0)").lastrowid
        c.execute('INSERT INTO ticket_log(mode,stake,result,payout,legs_ids_json,rules_json) VALUES(?,?,?,?,?,?)',
                  (MODE, entry['stake'], 'loss', 0, json.dumps([leg_id]), json.dumps(entry)))
    before = [tuple(r) for r in c.execute('SELECT * FROM pick_log')]
    a = SimpleNamespace(db=lambda: c)
    for _ in range(2):
        out = report(a, tmp_path)
        assert [e['id'] for e in out] == ['confirmed', 'unrelated']
        assert c.execute('SELECT result,payout FROM ticket_log WHERE id=1').fetchone()[:] == ('invalid_import_superseded', None)
        profit = c.execute('SELECT sum(payout-stake) FROM ticket_log WHERE payout IS NOT NULL').fetchone()[0]
        assert profit == -2 * confirmed['stake']
        assert [tuple(r) for r in c.execute('SELECT * FROM pick_log')] == before
    c.close()
