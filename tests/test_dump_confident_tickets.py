import pytest

from scripts import dump_confident_tickets as dump

def test_model_precedence_and_fail_closed(tmp_path):
    leg = dict(player='Fixture', market='PROP:SOG', line=1.5, game='fixture',
               league='nhl', starter=True, in_lineup=True, p_model=.91, p=.99,
               mid=.98, ask=.8, start_utc='2099-10-29T02:00:00Z')
    report = dict(date='2026-10-28', paper_tickets=[dict(legs=[leg, dict(leg, player='Other', game='other')])])
    text = dump.dump_tickets(report, tmp_path).read_text()
    assert '91.0000%' in text and '99.0000%' not in text
    assert '0.82810000' in text
    leg['ask'] = .7
    with pytest.raises(ValueError):
        dump.dump_tickets(report, tmp_path)


def test_cli_defaults_to_report_directory(tmp_path, monkeypatch):
    import json
    import sys

    report = tmp_path / 'confident_board.json'
    report.write_text(json.dumps(dict(date='2026-10-28', paper_tickets=[])))
    monkeypatch.setattr(sys, 'argv', ['dump_confident_tickets', str(report)])
    monkeypatch.setattr(dump, 'wave_dir', lambda day: pytest.fail('legacy output destination'))
    dump.main()
    assert 'Status: EMPTY' in (tmp_path / 'TICKETS_READY.md').read_text()


def test_started_and_unknown_tip_tickets_are_hidden(tmp_path):
    from datetime import datetime, timezone
    now = datetime(2026, 10, 29, 0, 6, tzinfo=timezone.utc)
    report = dict(date='2026-10-28', paper_tickets=[dict(legs=[dict(player='PHI expired', start_utc='2026-10-28T23:30:00Z')]), dict(legs=[dict(player='Unknown tip')])])
    text = dump.dump_tickets(report, tmp_path, now=now).read_text()
    assert 'Status: EMPTY' in text
    assert 'PHI expired' not in text and 'Unknown tip' not in text
