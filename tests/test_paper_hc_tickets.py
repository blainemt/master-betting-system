"""Review artifact reproducibility and temporary-database-only execution."""
from collections import Counter
import json
import math
from pathlib import Path
import socket
import sqlite3

import pytest

from engine import parlay_rules as rules
from research import paper_hc_tickets as paper


def test_review_artifact_is_reproducible_and_isolated(monkeypatch, tmp_path):
    monkeypatch.setenv('TMPDIR', str(tmp_path))
    monkeypatch.setenv('MB_SNAPSHOT_DB', '/forbidden/production.db')
    original_connect = sqlite3.connect
    opened = []

    def temp_only(database, *args, **kwargs):
        name = str(database)
        assert 'paper-hc-w4-' in name, f'Non-fixture database opened: {name}'
        assert 'master.db' in name or 'recorder.db' in name
        opened.append(name)
        return original_connect(database, *args, **kwargs)

    def no_network(*args, **kwargs):
        raise AssertionError('Network forbidden in paper fixture')

    monkeypatch.setattr(sqlite3, 'connect', temp_only)
    monkeypatch.setattr(socket, 'create_connection', no_network)
    monkeypatch.setattr(socket.socket, 'connect', no_network)
    result = paper.build_samples()
    import os
    assert os.environ['MB_SNAPSHOT_DB'] == '/forbidden/production.db'
    assert opened
    artifact = paper.ROOT / 'research/loop_runs/confident_picks_wave13_2026-10-28/W4_PAPER_TICKETS.json'
    assert result == json.loads(artifact.read_text())
    assert result['paper'] and result['synthetic_confirmations'] and not result['orders_placed']
    assert result['baseline'] == dict(admitted=0, failures={'Prop requires a starter in the confirmed lineup': 28})
    assert result['admitted'] == result['searched'] == len(result['confirmations']) == 28
    assert not result['truncated']
    assert [ticket['n_legs'] for ticket in result['tickets']] == [2, 3, 4]
    fixtures = json.loads(paper.FIXTURE.read_text())
    for ticket in result['tickets']:
        legs = ticket['legs']
        assert len(legs) == ticket['n_legs']
        assert max(Counter(r['event_id'] for r in legs).values()) <= 2
        assert len({r['player'] for r in legs}) == len(legs)
        for leg in legs:
            source = next(r for r in fixtures if r['kalshi_ticker'] == leg['kalshi_ticker'])
            assert leg['ask'] == source['ask']
            assert leg['p'] == source['p_model']
            assert leg['contract_side'] == 'no'
        assert ticket['joint_p'] == pytest.approx(math.prod(r['p'] for r in legs))
        quote = rules.quote_estimate([r['ask'] for r in legs])
        assert ticket['quote_estimate'] == quote
        assert ticket['est_return_10'] == pytest.approx(10 / quote['est_cost_per_contract'])
        assert ticket['est_profit_10'] == pytest.approx(ticket['est_return_10'] - 10)
