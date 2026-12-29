"""v4 design-system routes: private product pages, public subscriber pages, paywall and billing stubs."""
import io
import json
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import app
import entitlements
import ui_product


def get(path, method='GET', body=b''):
    h = object.__new__(app.H); h.path = path; h.wfile = io.BytesIO(); codes = []
    h.send_response = codes.append; h.send_header = lambda *a: None; h.end_headers = lambda: None
    h.headers = {'Content-Length': str(len(body))}; h.rfile = io.BytesIO(body)
    (h.do_POST if method == 'POST' else h.do_GET)()
    return codes[0], h.wfile.getvalue().decode()


class DesignRoutes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); d = self.tmp.name
        self.stack = [patch.object(app, 'DB', d + '/master.db'), patch.dict(os.environ, {'MB_DATA_DIR': d}),
                      patch('app.fetch', side_effect=AssertionError('network forbidden'))]
        for p in self.stack: p.start()
        app.init(); ui_product._cache.clear()
        today = datetime.now(ui_product.PT).date().isoformat()
        start = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
        rows = [dict(rank=i + 1, player='<script>x</script>' if i == 0 else f'Player {i}', league='nhl' if i % 2 else 'nba', game_label='A@B',
                     start_utc=start, market='PROP:player_shots_on_goal', line=2.5, selection='under', honest_prob=.8 - i / 100,
                     model_prob=.85, market_nv=.7, venue='Dabble') for i in range(10)]
        with sqlite3.connect(app.DB) as c:
            c.execute('CREATE TABLE IF NOT EXISTS list_snapshots(id INTEGER PRIMARY KEY,tag,list_date,version,created_at,content_sha,n,rows_json,params_json)')
            c.execute('CREATE TABLE IF NOT EXISTS list_grades(snapshot_id,idx,result,graded_at)')
            c.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?)',
                      ('list:best20', today, 1, datetime.now(timezone.utc).isoformat(), 10, json.dumps(rows), '{}'))

    def tearDown(self):
        for p in reversed(self.stack): p.stop()
        self.tmp.cleanup(); ui_product._cache.clear()

    def test_private_pages_render_and_escape(self):
        for route, text in [('/best20', 'Ranked by Honest %'.lower()), ('/kalshi', 'Kalshi plan'), ('/track', 'Placed bets'), ('/moves', 'Line movement'), ('/', 'Today’s best picks')]:
            with self.subTest(route=route):
                code, body = get(route)
                self.assertEqual(code, 200, body[:500])
                self.assertIn(text, body if text != text.lower() else body.lower())
                self.assertNotIn('<script>x</script>', body)
        code, body = get('/best20?sport=nhl')
        self.assertIn('Player 1', body); self.assertNotIn('Player 2<', body)
        self.assertIn('78.0%', get('/best20')[1])  # honest % shown from the frozen row

    def test_public_shell_has_no_private_links_and_paywall_hides_values(self):
        code, body = get('/p/picks')
        self.assertEqual(code, 200)
        for private in ('/track', '/kalshi', '/ledger', '/bankroll', 'slipFab', 'openSettings'):
            self.assertNotIn(private, body)
        self.assertIn('Start with a $1 first week', body)
        self.assertIn('Player 2', body)                       # free preview: top 3
        for hidden in ('Player 3', 'Player 9'): self.assertNotIn(hidden, body)  # locked rows never sent
        self.assertIn('7 more picks today', body)
        with patch.dict(os.environ, {'DEV_MEMBER': '1'}):
            self.assertIn('Player 9', get('/p/picks')[1])

    def test_public_pages_and_billing_stubs(self):
        for route, text in [('/landing', 'Track record'), ('/pricing', '$9.99'), ('/signin', 'Email me a link'), ('/account', 'Free preview')]:
            with self.subTest(route=route):
                code, body = get(route); self.assertEqual(code, 200); self.assertIn(text, body)
        self.assertEqual(get('/billing/webhook')[0], 501)
        self.assertEqual(get('/billing/webhook', 'POST')[0], 501)
        code, body = get('/billing/checkout', 'POST'); self.assertEqual(code, 200); self.assertIn('nothing was charged', body)
        code, body = get('/signin', 'POST', b'email=a%40b.com'); self.assertEqual(code, 200); self.assertIn('no email was sent', body)
        self.assertFalse(entitlements.is_member()); self.assertFalse(entitlements.checkout_ready())
        self.assertEqual(entitlements.PLAN['price_usd'], 9.99)

    def test_subscriber_record_and_compliance(self):
        for route in ('/record', '/p/parlays', '/terms', '/privacy', '/refunds', '/responsible'):
            code, body = get(route)
            self.assertEqual(code, 200)
            for text in ('21+', '1-800-GAMBLER', '/terms', '/privacy', '/refunds', '/responsible'):
                self.assertIn(text, body)
            self.assertNotIn('<script>x</script>', body)
            for text in ('referral', 'affiliate', 'yes_ask', 'combined_ask', 'multiplier'):
                self.assertNotIn(text, body.lower())
        body = get('/record')[1]
        self.assertIn('Pending', body)
        self.assertIn('published ', body)
        self.assertIn('before lock', body)
        self.assertIn('Nothing graded yet', body)
        self.assertIn('DRAFT — for lawyer review, not in effect', get('/terms')[1])

    def test_record_uses_zero_based_grades_and_excludes_late(self):
        with sqlite3.connect(app.DB) as c:
            sid, source = c.execute('SELECT id,rows_json FROM list_snapshots').fetchone()
            rows = json.loads(source)
            rows[2]['start_utc'] = '2000-01-01T00:00:00+00:00'
            c.execute('UPDATE list_snapshots SET rows_json=? WHERE id=?', (json.dumps(rows), sid))
            c.executemany('INSERT INTO list_grades(snapshot_id,idx,result) VALUES(?,?,?)', [(sid,0,'win'), (sid,1,'loss'), (sid,2,'win'), (sid,3,'push')])
        body = get('/record')[1]
        self.assertIn('Running W-L: 1-1', body)
        self.assertIn('not pregame', body)
        for text in ('Hit', 'Miss', 'Push', 'Pending', '79.5%'):
            self.assertIn(text, body)

    def test_signal_only_member_gating_and_escaping(self):
        plan = {'combo_test': {'legs': [{'player': '<script>SECRET</script>', 'strike': '2+ points', 'model': .81, 'ticker': 'KXNBAPTS-EVENT-LEG', 'yes_ask': .123456, 'multiplier': 98765}]}}
        with patch('ui_subscriber.load_json', return_value=plan):
            self.assertNotIn('SECRET', get('/p/parlays')[1])
            with patch.dict(os.environ, {'DEV_MEMBER': '1'}):
                body = get('/p/parlays')[1]
                self.assertIn('&lt;script&gt;SECRET', body)
                self.assertIn('81.0%', body)
                self.assertIn('https://kalshi.com/markets/kxnbapts', body)
                for text in ('0.123456', '98765', 'yes_ask', 'payout', 'multiplier'):
                    self.assertNotIn(text, body)
                self.assertIn('We never place bets or hold funds for you.', body)

    def test_share_card_design_and_receipt_integrity(self):
        import ui_share
        import xml.etree.ElementTree as ET
        today = ui_product.today_pt().isoformat()
        with sqlite3.connect(app.DB) as c:
            sid, source = c.execute('SELECT id,rows_json FROM list_snapshots').fetchone()
            rows = json.loads(source)
            rows[1]['selection'] = 'over'
            rows[2]['start_utc'] = '2000-01-01T00:00:00+00:00'
            rows.extend([dict(rows[1], player='Long player name ' * 30) for _ in range(3)])
            c.execute('UPDATE list_snapshots SET rows_json=? WHERE id=?', (json.dumps(rows), sid))
            c.executemany('INSERT INTO list_grades(snapshot_id,idx,result) VALUES(?,?,?)',
                          [(sid, 0, 'win'), (sid, 1, 'loss'), (sid, 2, 'win'), (sid, 3, 'push')])
        for kind in ('pick', 'top', 'receipt'):
            body = ui_share.svg(app, kind, {'date': [today]})
            ET.fromstring(body)
            for value in ('MASTER BETTING', 'HONEST %', '21+ · Not a guarantee · 1-800-GAMBLER', 'Published ', 'before lock'):
                self.assertIn(value, body)
            self.assertNotIn('<script>x</script>', body)
            self.assertIn('&lt;script&gt;x&lt;/script&gt;', body)
            for value in ('ref=', 'referral', 'promo code'):
                self.assertNotIn(value, body.lower())
        top = ui_share.svg(app, 'top', {})
        self.assertIn('>Less<', top)
        self.assertIn('>More<', top)
        receipt = ui_share.svg(app, 'receipt', {'date': [today]})
        for value in ('W-L 1-1', '>Hit<', '>Miss<', '>Push<', '>Pending<', '79.5%', 'Late · excluded', '+3 more (full record at /record)'):
            self.assertIn(value, receipt)
        late = ui_share.svg(app, 'pick', {'rank': ['3']})
        self.assertIn('published after start', late)
        self.assertNotIn('before lock', late)
        with patch('ui_share.history', return_value=[dict(rows[1], day=today, published=None, market_nv=None, honest_prob=None, model_prob=None)]):
            body = ui_share.svg(app, 'pick', {'rank': ['2']})
            self.assertIn('>—<', body)
            self.assertIn('lock timing unknown', body)
        with patch('ui_share.history', return_value=[dict(rows[1], day=today, player='Very long name ' * 40)]):
            self.assertIn('…', ui_share.svg(app, 'top', {}))

    def test_share_svg_fallback_and_png(self):
        import ui_share
        with patch('ui_share.shutil.which', return_value=None):
            for route in ('/share/pick.png?rank=1', '/share/top.svg', '/share/receipt.png?date=2026-10-29'):
                code, body = get(route)
                self.assertEqual(code, 200)
                self.assertIn('<svg', body)
                self.assertIn('1200', body)
                self.assertIn('1-800-GAMBLER', body)
                self.assertNotIn('<script>x</script>', body)
        content, ctype = ui_share.artifact(app, 'pick', 'png', {'rank':['1']})
        self.assertIn(ctype, ('image/png', 'image/svg+xml; charset=utf-8'))
        if ctype == 'image/png': self.assertTrue(content.startswith(b'\x89PNG'))
        self.assertFalse(any(route.startswith('/share') for route in entitlements.PUBLIC_ROUTES))
