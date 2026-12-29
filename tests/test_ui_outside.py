"""Offline evidence and HTTP route checks; no upstream requests."""
import io
import json
from types import SimpleNamespace
from unittest.mock import patch

import ui_outside as ui

APP = SimpleNamespace(page=lambda title, body, active: body)


def test_missing_and_invalid(tmp_path):
    path = tmp_path / 'outside_models.json'
    for content in (None, '{', '[]'):
        if content is not None:
            path.write_text(content)
        body = ui.render(APP, path=path)
        assert 'No saved evidence' in body
        assert 'N unavailable' in body
        assert 'NO-GO' in body and 'PAPER' in body


def test_present_saved_evidence_and_gap_order(tmp_path):
    path = tmp_path / 'outside_models.json'
    def row(event, lines, sides=('home', 'home')):
        return dict(capper='<source>', event_id=event, observations=[dict(source='<script>', selection=side, line=line, proof_tier='excluded') for side, line in zip(sides, lines)])
    path.write_text(json.dumps(dict(as_of='2026-10-21', canonical_rows=42,
        go_status={'sam': 'NO-GO: forward N=0'}, tiers={'A_self_post': 2},
        results={'sam/nfl/A': {'n': 2, 'value_add': {'status': 'underpowered'}}},
        disagreements=[row('small', [1, 2]), row('big', [1, 5]), row('opposite', [-7, 7], ('home', 'away'))])))
    body = ui.render(APP, path=path)
    assert 'Canonical N: 42' in body and 'underpowered' in body
    assert body.index('<td>big</td>') < body.index('<td>small</td>') < body.index('<td>opposite</td>')
    assert '4 points' in body and 'Not comparable / unavailable' in body
    assert '&lt;script&gt;' in body and '<script>' not in body
    assert 'sensitivity only' in body and 'not live market edges' in body


def test_outside_http_200(tmp_path):
    import app
    handler = object.__new__(app.H)
    handler.path = '/outside'
    handler.wfile = io.BytesIO()
    codes = []
    handler.send_response = codes.append
    handler.send_header = lambda *args: None
    handler.end_headers = lambda: None
    with patch.dict('os.environ', {'MB_DATA_DIR': str(tmp_path)}), patch.object(app, 'page', APP.page):
        handler.do_GET()
    assert codes == [200]
    assert b'No saved evidence' in handler.wfile.getvalue()


def test_navigation_only_in_more():
    from pathlib import Path
    source = Path('app.py').read_text()
    assert '<a href=/outside>Outside</a>' in source.split('<template id=moreNav>', 1)[1].split('</template>', 1)[0]
    assert 'nav += \'<button data-drawer="moreNav">More</button>\'' in source
    import app
    body = app.page('Test', '', 'outside')
    bottom = body.split('<nav class=bottom>', 1)[1].split('</nav>', 1)[0]
    assert 'href="/outside"' not in bottom
    assert 'data-drawer="moreNav"' in bottom


def test_forward_status_and_frozen_overlap(tmp_path):
    import app
    db = str(tmp_path / 'app.db')
    with patch.object(app, 'DB', db):
        app.init()
        with app.db() as c:
            c.execute("INSERT INTO events(event_id,league,start_utc,home,away) VALUES('e','nfl','2099-10-29T00:00Z','Home','Away')")
            c.execute("INSERT INTO meta(k,v) VALUES('outside_models:sam_nfl',?)", (json.dumps(dict(status='ok',last_run='2026-10-28T12:00Z',frozen_total=1)),))
            c.execute("INSERT INTO capper_picks(created_at,capper,league,event_id,market,selection,line,notes) VALUES('2026-10-28T12:00Z','sam','nfl','e','SPREAD','away',3,'live first-seen capture')")
            for source, side, line, stamp in [('candidates','home',-5,'2026-10-28T11:00Z'),('capper:sasser','home',-99,'2026-10-28T13:00Z'),('candidates','home',-100,'2099-10-30T00:00Z')]:
                c.execute("INSERT INTO pick_log(league,event_id,market,selection,line,shown_at,ranking_source) VALUES('nfl','e','SPREAD',?,?,?,?)", (side,line,stamp,source))
        body = ui.render(app, path=tmp_path / 'missing.json')
        assert 'Latest collector status' in body and 'sam_nfl' in body
        assert '+2 points' in body and 'Opposing sides' in body
        assert '2026-10-28T11:00Z' in body and '2026-10-28T12:00Z' in body
        assert '-99' not in body and '-100' not in body
        assert 'NO-GO' in body


def test_forward_empty_without_database():
    body = ui.forward_evidence(APP)
    assert 'No collector runs recorded' in body
    assert 'No comparable overlap' in body
