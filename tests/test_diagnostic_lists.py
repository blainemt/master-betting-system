"""Diagnostic lists are labelled, uncertified, and never frozen into official snapshots."""
import json
import sqlite3
import tempfile
from pathlib import Path
from unittest.mock import patch
import daily_top50 as d
import diagnostic_lists as dl
import top_lists as t


def test_mark_and_wrap_never_claim_certified():
    data = dl.wrap(dict(rows=[dict(who='A', hit_prob=0.7, reason='')], rules=dict(source='pool')),
                   'props50', 'nba', '2026-11-10')
    assert data['certified'] is False
    assert data['diagnostic'] is True
    assert data['uncertified_label'] == dl.UNCERTIFIED
    assert data['tag'] == 'diagnostic:props50:nba'
    assert not data['tag'].startswith('list:')
    assert data['rows'][0]['certified'] is False
    assert dl.UNCERTIFIED in data['rows'][0]['reason']
    assert dl.UNCERTIFIED in data['banner']


def test_freeze_refuses_diagnostic_payload():
    c = sqlite3.connect(':memory:')
    d.ensure(c)
    try:
        d.freeze(c, dict(diagnostic=True, tag='diagnostic:all100:nba', date='2026-11-10',
                         generated_at='2026-11-10T18:00:00+00:00', kind='all100', sport='nba', rows=[]))
        raise AssertionError('freeze should have refused')
    except ValueError as exc:
        assert 'diagnostic' in str(exc).lower()
    assert c.execute('SELECT count(*) FROM list_snapshots').fetchone()[0] == 0


def test_saved_markdown_carries_banner(tmp_path):
    data = dl.wrap(dict(rows=[dict(rank=1, who='Test', game='A @ B', start_pt='4:00 PM PT',
                                   market='points', market_label='Points', selection='under',
                                   line=1.5, venue='Dabble', hit_prob=0.61, reason='')],
                        generated_at='2026-11-10T18:00:00+00:00', rules={}),
                   'props50', 'nba', '2026-11-10')
    written = dl.write({'props50:nba': data}, outdir=tmp_path)
    md = Path(written[0]['md']).read_text()
    assert dl.UNCERTIFIED in md
    payload = json.loads(Path(written[0]['json']).read_text())
    assert payload['certified'] is False
    assert payload['rows'][0]['uncertified_label'] == dl.UNCERTIFIED
