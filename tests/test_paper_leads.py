import json
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import edge_log
import paper_leads as p
from recorder.storage import connect, insert


class _FrozenDT(datetime):
    """Freeze the generator and logger at the same fixture time."""
    FROZEN = None
    @classmethod
    def now(cls, tz=None):
        return cls.FROZEN.replace(tzinfo=None) if tz is None else cls.FROZEN.astimezone(tz)

class PaperLeadsTests(unittest.TestCase):
    def setUp(self):
        _FrozenDT.FROZEN = datetime(2026, 10, 21, 11, 5, tzinfo=timezone.utc)
        for module in ('edge_log', 'paper_leads'):
            clock = patch(module + '.datetime', _FrozenDT)
            clock.start()
            self.addCleanup(clock.stop)
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.env=patch.dict(os.environ,MB_DATA_DIR=str(self.root),MB_SNAPSHOT_DB=str(self.root/'snapshots.db'))
        self.env.start()
        self.c=connect();self.c.close()
        self.path=self.root/'app.db'
        @contextmanager
        def db():
            c=sqlite3.connect(self.path);c.row_factory=sqlite3.Row
            try:
                with c:yield c
            finally:c.close()
        self.a=type('App',(),{'db':staticmethod(db)})()
        with db() as c:
            edge_log.init(c)
            c.execute('CREATE TABLE events(event_id TEXT, start_utc TEXT)')
            c.execute("INSERT INTO events VALUES('e','2026-10-22T12:00:00Z')")
        self.leg=dict(league='nhl',event_id='e',market='PROP:player_shots_on_goal',player='Player')
    def tearDown(self):self.env.stop();self.tmp.cleanup()
    def pair(self,at,line=2.5,book='Bovada',over=-110,under=-110):
        with connect() as c:
            for side,price in [('over',over),('under',under)]:
                insert(c,'line_snapshot',source=book,league='nhl',event_id='e',market=self.leg['market'],player='Player',selection=side,line=line,price=price,fetched_at=at,slot=at)
    def row(self):
        with self.a.db() as c:return dict(c.execute('SELECT * FROM pick_log').fetchone())
    def test_empty(self):self.assertEqual(p.snapshot(self.leg,'2026-10-21T12:00:00Z'),[])
    def test_no_future(self):
        self.pair('2026-10-22T12:00:00Z');self.assertEqual(p.snapshot(self.leg,'2026-10-21T12:00:00Z'),[])
    def test_pair_not_across_times(self):
        with connect() as c:
            for side,at in [('over','2026-10-21T11:00:00Z'),('under','2026-10-21T12:00:00Z')]:
                insert(c,'line_snapshot',source='Bovada',league='nhl',event_id='e',market=self.leg['market'],player='Player',selection=side,line=2.5,price=-110,fetched_at=at,slot=at)
        self.assertEqual(p.snapshot(self.leg,'2026-10-22T00:00:00Z'),[])
    def test_earliest(self):
        self.pair('2026-10-21T11:00:00Z');self.pair('2026-10-21T12:00:00Z',3.5)
        self.assertEqual(p.snapshot(self.leg,'2026-10-22T00:00:00Z',True)[0]['line'],2.5)
    def test_info(self):
        self.pair('2026-10-21T11:00:00Z');self.pair('2026-10-21T11:00:00Z',book='Pinnacle',over=100,under=-120)
        d=p.info(p.snapshot(self.leg,'2026-10-21T12:00:00Z'),2.5,'over')
        self.assertEqual(d['best_book'],'Pinnacle');self.assertAlmostEqual(p.novig(-110,-110),.5)
    def test_generate_nhl_once(self):
        self.pair('2026-10-21T11:00:00Z')
        first=p.generate(self.a,'2026-10-21T11:05:00Z')
        self.assertEqual(len(first),1);self.assertEqual(first[0]['angle'],'nhl_sog_early')
        self.assertEqual(p.generate(self.a,'2026-10-21T11:06:00Z'),[])
        self.assertIn('paper:nhl_sog_early',json.loads(self.row()['flags']))
        self.assertTrue(json.loads(self.row()['book_prices_json']))
    def test_generate_no_backfill(self):
        self.pair('2026-10-21T11:00:00Z')
        self.assertEqual(p.generate(self.a,'2026-10-21T11:16:00Z'),[])
    def test_artifact_hash(self):
        artifact=json.loads((p.ROOT/'research/nfl_resid_v1.json').read_text())
        self.assertEqual(artifact.pop('sha256'),p.FROZEN_HASH)
        import hashlib
        self.assertEqual(hashlib.sha256(json.dumps(artifact,sort_keys=True).encode()).hexdigest(),p.FROZEN_HASH)
        self.assertTrue(all(v['last_date']<'2026-03-01' for v in artifact['markets'].values()))

    def test_b2b_requires_identity_and_prior_schedule(self):
        from recorder.storage import insert
        event=dict(event_id='e',start_utc='2026-10-22T12:00:00Z')
        now='2026-10-21T11:05:00Z'
        self.assertFalse(p.back_to_back(event,'Player',now))
        with connect() as c:
            insert(c,'lineup_snapshot',source='free',league='nhl',event_id='e',team='ABC',player='Player',fetched_at=now,slot=now)
            for eid,day in [('e','22'),('prior','21')]:
                insert(c,'event_snapshot',source='free',league='nhl',event_id=eid,start_utc='2026-10-'+day+'T12:00:00Z',home_abbr='ABC',away_abbr='DEF',fetched_at=now,slot=now)
        self.assertTrue(p.back_to_back(event,'Player',now))
        self.pair('2026-10-21T11:00:00Z')
        generated=p.generate(self.a,now)
        under=next(r for r in generated if r['angle']=='nhl_sog_b2b_under')
        self.assertEqual(under['selection'],'under')
        self.assertIn('paper:nhl_sog_b2b_under',under['flags'])

    def test_review_gates_and_stop(self):
        from models.pick_tracking import paper_review
        rows=[dict(id=i,event_id=str(i),player='P',market='SOG',selection='under',shown_at='2026-10-21',result='win' if i%10 else 'loss',profit=1 if i%10 else -1,line_clv=1 if i%10 else -1,flags='[]') for i in range(200)]
        self.assertFalse(paper_review(rows[:199])['go'])
        card=paper_review(rows)
        self.assertTrue(card['go']);self.assertTrue(card['pause_new_entries'])
        self.assertFalse(card['automatic_promotion'])
        rows[0]['flags']='["paper:stop:time_leakage"]'
        self.assertFalse(paper_review(rows)['go'])
        self.assertEqual(paper_review(rows)['status'],'stop: integrity failure')

    def test_sparse_and_void_review(self):
        from models.pick_tracking import paper_review
        rows=[dict(event_id='one',player=str(i),market='SOG',selection='over',shown_at='2026-10-21',result='win',profit=1,line_clv=1,flags='[]') for i in range(200)]
        self.assertFalse(paper_review(rows)['go'])
        self.assertIsNone(paper_review(rows)['roi_ci95'])
        rows[0]['result']='void'
        self.assertEqual(paper_review(rows)['n'],199)

    def test_render_all_paper_tags_filters_and_stored_clv(self):
        with self.a.db() as c:
            for player,tag,source in [('<script>','paper:external','other'),('PendingPlayer','paper:nhl_sog_early','paper_leads')]:
                c.execute("INSERT INTO pick_log(player,flags,ranking_source,selection,line,market_nv,venue_price,venue) VALUES(?,?,?,'over',2.5,.55,-110,'Bovada')",(player,json.dumps([tag]),source))
            c.execute('CREATE TABLE pick_settlement(pick_id INTEGER PRIMARY KEY,payload TEXT)')
            c.execute('INSERT INTO pick_settlement VALUES(1,?)',(json.dumps(dict(result='win',prob_clv=.025,line_clv=0,grading_status='settled')),))
        html=p.render(self.a)
        self.assertIn('&lt;script&gt;',html)
        self.assertNotIn('<script>',html)
        self.assertIn('+2.5%',html)
        self.assertIn('+0',html)
        self.assertIn('—',html)
        self.assertIn('models.pick_tracking.update(a)',html)
        filtered=p.render(self.a,angle='paper:external',status='settled')
        self.assertIn('&lt;script&gt;',filtered)
        self.assertNotIn('PendingPlayer',filtered)
        self.assertNotIn('&lt;script&gt;',p.render(self.a,status='pending'))

    def test_render_without_settlement_table(self):
        self.assertIn('No recorded paper leads',p.render(self.a))
