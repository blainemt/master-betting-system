import json
from datetime import datetime

from scripts import daily_settlements_20261103 as capture


def test_confirmed_prefix_fill_uses_only_matching_execution_log(tmp_path, monkeypatch):
    monkeypatch.setattr(capture,'ROOT',tmp_path)
    source=tmp_path/'data/real_bets';source.mkdir(parents=True)
    legs=source/'live_legs.json'
    legs.write_text(json.dumps({'legs':[dict(ticker='leg',player='Player')]}))
    stamp='2026-11-03T04:41:17Z'
    receipt=dict(market='prefix',filled_utc=stamp,contracts=108.94,stake=2.61)
    (source/'live_receipt.json').write_text(json.dumps(receipt))
    log=tmp_path/'data/live_snipe';log.mkdir()
    executed=dict(ts=datetime.fromisoformat(stamp).timestamp()-1,stage='accept_sent',tag='LIVE2B',market='prefix-exact',resp=[204,{}])
    fp=log/'combos_2026-11-02_k3.jsonl';fp.write_text(json.dumps(executed)+'\n')
    original,corrected=capture.receipts()
    assert original['market_ticker']=='prefix'
    assert corrected['market_ticker']=='prefix-exact' and corrected['supersedes_receipt']==original['id']
    assert corrected['legs']==original['legs']
    # An unaccepted quote, another fill time, or ambiguity cannot resolve a ticker.
    for record in (dict(executed,stage='quote'),dict(executed,resp=[400,{}]),dict(executed,ts=executed['ts']-120)):
        fp.write_text(json.dumps(record)+'\n')
        assert len(capture.receipts())==1
    fp.write_text(json.dumps(executed)+'\n'+json.dumps(dict(executed,market='prefix-other'))+'\n')
    assert len(capture.receipts())==1
    assert json.loads((source/'live_receipt.json').read_text())==receipt
