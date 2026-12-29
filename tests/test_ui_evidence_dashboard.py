"""Evidence pages use saved observations and expose unavailable gates."""
import contextlib
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import ui_evidence as ui


def test_saved_reliability_empty_and_detail_escape():
    empty = ui.model_tables({'buckets': [{'lo': .89, 'hi': 1, 'n': 0}]})
    assert 'Not enough data' in empty
    assert '89%–100%' in empty
    body = ui.model_tables({'detail': [{'source': 'pick_log', 'league': 'nba', 'mtype': '<points>',
        'bucket': '90-95', 'n': 10, 'pred_mean': .92, 'hit_rate': .8, 'wilson95': [.49, .94]}]})
    assert '&lt;points&gt;' in body
    assert 'Wilson 95%' in body
    assert '10' in body


def test_paper_progress_and_no_clv_artifact():
    class DB:
        def execute(self, sql):
            return []
    app = SimpleNamespace(db=lambda: contextlib.nullcontext(DB()), page=lambda title, body, active: body)
    with tempfile.TemporaryDirectory() as d, patch.dict('os.environ', {'MB_DATA_DIR': d}), patch('paper_leads.render', return_value=''):
        body = ui.paper(app)
    for text in ('Remaining to 200', 'CLV ties', 'Missing CLV', '≥200', '≥10 game clusters',
                 'promotion is never automatic', 'No saved CLV scorecard', 'scripts/clv_report.py'):
        assert text in body


def test_calibration_uses_saved_detail_and_unders_markets():
    report = dict(n_rows=0, buckets={}, markets={}, qualifies={})
    app = SimpleNamespace(db=lambda: contextlib.nullcontext(None), load_backtests=lambda: {},
                          page=lambda title, body, active: body)
    with patch('unders_tracking.report', return_value=report), patch.object(ui, 'artifact', return_value={}):
        body = ui.calibration(app)
    assert 'By sport / market' in body
    assert 'Not enough data' in body
    assert 'No readable 89% report' in body
    assert 'Qualified markets: 0' in body


def test_89_buckets_populated_and_empty_and_unders_markets():
    app = SimpleNamespace(db=lambda: contextlib.nullcontext(None), load_backtests=lambda: {},
                          page=lambda title, body, active: body)
    saved = {'calibration': {'pick_log': {'pregame': {'<venue>': {
        'model_ge89': {'n': 10, 'mean_p': .92, 'hit_rate': .8, 'wilson95': [.49, .94]},
        'market_ge89': {'n': 0, 'mean_p': None, 'hit_rate': None, 'wilson95': [None, None]}}}}}}
    report = dict(n_rows=0, buckets={}, markets={}, qualifies={})
    with patch('unders_tracking.report', return_value=report), patch.object(ui, 'artifact', side_effect=[{}, saved]):
        body = ui.calibration(app)
    for text in ('&lt;venue&gt;', 'model_ge89', 'market_ge89', '92.0%', '80.0%', 'Not enough data', 'Wilson 95%'):
        assert text in body


def test_early_season_saved_counts_and_no_invented_go():
    ledger = {'forward_first_entries': 26, 'forward_grades': {'win': 7, 'loss': 7, 'push': 0}}
    tonight = {'latest': [{'away': '<away>', 'home': 'Home', 'timing': 'pregame',
                            'closing_status': 'scheduled_quote_not_close'}]}
    with patch.object(ui, 'artifact', side_effect=[ledger, tonight]):
        body = ui.early_season_card()
    for text in ('26', '&lt;away&gt;', 'scheduled_quote_not_close', 'PAPER · COLLECTING',
                 'first pregame entries', 'GO eligibility are unmeasured'):
        assert text in body
    assert 'badge ok' not in body
    with patch.object(ui, 'artifact', return_value={}):
        assert 'no readable saved paper ledger' in ui.early_season_card()


def test_populated_unders_market_table():
    app = SimpleNamespace(db=lambda: contextlib.nullcontext(None), load_backtests=lambda: {},
                          page=lambda title, body, active: body)
    market = {'n': 12, 'hits': 8, 'hit_rate': 8/12, 'model': .7, 'gap': 8/12-.7,
              'lo': .39, 'hi': .86}
    report = dict(n_rows=12, buckets={'70–80%': market}, markets={'nba / <points>': market}, qualifies={})
    with patch('unders_tracking.report', return_value=report), patch.object(ui, 'artifact', return_value={}):
        body = ui.calibration(app)
    assert 'nba / &lt;points&gt;' in body
    assert '66.7%' in body
    assert '70.0%' in body
