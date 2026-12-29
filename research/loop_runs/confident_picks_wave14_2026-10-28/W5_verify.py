"""Read-only saved-board/render consistency check; run from the repository root."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import ui_placeable
import ui_status

DAY = '2026-10-28'


def verify():
    report = json.loads((ROOT / 'research/cal89' / f'confident_board_{DAY}.json').read_text())
    assert report['date'] == DAY and report['offline'] and report['paper']
    assert report['readiness']['orders_placed'] is False
    legs, tickets = len(report['placeable']['rows']), len(report['paper_tickets'])
    assert legs == len(report['admitted_legs']) == report['readiness']['admitted']
    assert tickets == report['readiness']['paper_tickets']
    app = SimpleNamespace(DB=ROOT / 'data/master.db', PT=ZoneInfo('America/Los_Angeles'),
                          page=lambda title, body, active: body)
    assert ui_status.latest_rebuild(DAY)['generated_at'] == report['generated_at']
    checks = {}
    for name, body in [('shared_status_card', ui_status.confident_picks_card(app, DAY)),
                       ('placeable', ui_placeable.view(app, {'date': [DAY]}))]:
        for expected in ('SYSTEM READY (offline rebuild completed)', report['generated_at'],
                         f'Placeable admitted count: <b>{legs}</b>',
                         f'HC paper ticket count: <b>{tickets}</b>',
                         'PAPER', 'scripts/nhl_neartip_capture.py',
                         'doc=w6_calibration', 'doc=w12_decision'):
            assert expected in body, (name, expected)
        assert ('TONIGHT EMPTY' in body) == (legs == 0)
        checks[name] = 'PASS'
    return dict(generated_at=report['generated_at'], admitted=legs, paper_tickets=tickets,
                readiness=report['readiness'], rendering=checks)


if __name__ == '__main__':
    print(json.dumps(verify(), indent=2))
