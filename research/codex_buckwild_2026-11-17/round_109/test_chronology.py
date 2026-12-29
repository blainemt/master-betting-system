import datetime as dt, json, sqlite3, tempfile, unittest
from pathlib import Path
import chronology as c

class AuditTest(unittest.TestCase):
    def setUp(self):
        self.base=Path(tempfile.mkdtemp(prefix='r109-fixture-'))
        self.cap=self.base/'captures'; self.pre=self.base/'pregame'; self.cap.mkdir(); self.pre.mkdir()
        self.db=self.base/'test.db'; self.start=c.p4.parse('2026-11-24T01:00:00+00:00'); self.now=self.start+dt.timedelta(hours=25)
        conn=sqlite3.connect(self.db)
        conn.execute('CREATE TABLE kalshi_ladder_snapshot (league TEXT,event_id TEXT,start_utc TEXT,ticker TEXT,kalshi_event TEXT,market TEXT,player TEXT,line REAL,no_ask REAL,no_ask_size REAL,fetched_at TEXT)')
        conn.commit(); conn.close()
        self.leg={'ticker':'TEST','kalshi_event':'EV','market':'PROP:player_receptions','player':'A','line':5.5,'start_utc':self.start.isoformat(),'fetched_at':(self.start-dt.timedelta(hours=1)).isoformat(),'no_ask':0.92,'no_ask_size':5,'event_id':'1'}
    def writecap(self,legs=None,at=None,game='1',name='1.json',pregame=False):
        data={'protocol':'R101-P4','game':game,'start_utc':self.start.isoformat(),'captured_at':(at or self.start+dt.timedelta(minutes=1)).isoformat(),'legs':legs if legs is not None else [self.leg]}
        (self.pre if pregame else self.cap).joinpath(name).write_text(json.dumps(data))
    def insert(self,leg):
        conn=sqlite3.connect(self.db); keys=('league','event_id','start_utc','ticker','kalshi_event','market','player','line','no_ask','no_ask_size','fetched_at')
        row=dict(leg,league='nfl'); conn.execute('INSERT INTO kalshi_ladder_snapshot VALUES (?,?,?,?,?,?,?,?,?,?,?)',[row[k] for k in keys]); conn.commit(); conn.close()
    def audit(self): return c.audit('1',self.start,self.now,self.cap,self.pre,self.db)
    def test_late_insertion_and_proof(self):
        self.writecap(); self.writecap(at=self.start-dt.timedelta(minutes=30),name='1-a.json',pregame=True); self.insert(self.leg)
        self.insert(dict(self.leg,fetched_at=(self.start-dt.timedelta(minutes=15)).isoformat(),no_ask=.94))
        r=self.audit(); self.assertEqual((r['changed'],r['missing_pregame_proof']),(1,0))
    def test_last_outside_band_removes_and_missing_proof(self):
        self.writecap(); self.insert(self.leg); self.insert(dict(self.leg,fetched_at=(self.start-dt.timedelta(minutes=10)).isoformat(),no_ask=.80))
        r=self.audit(); self.assertEqual((r['removed'],r['missing_pregame_proof']),(1,1))
    def test_invalid_pregame_times_rejected(self):
        self.writecap(); self.insert(self.leg)
        self.writecap(at=self.start+dt.timedelta(seconds=1),name='1-after.json',pregame=True)
        self.writecap(at=self.start-dt.timedelta(hours=2),name='1-futurequote.json',pregame=True)
        r=self.audit(); self.assertEqual((r['invalid_pregame_receipts'],r['missing_pregame_proof']),(2,1))
    def test_missing_and_bad_capture(self):
        self.assertEqual(self.audit()['status'],'missing_capture'); self.writecap(game='2'); self.assertEqual(self.audit()['status'],'invalid_capture')
    def test_guard(self):
        with self.assertRaises(ValueError): c.audit('1',self.start,self.start+dt.timedelta(hours=23),self.cap,self.pre,self.db)
    def test_exact_boundary_and_db_failure(self):
        self.writecap(); self.insert(self.leg)
        r=c.audit('1',self.start,self.start+dt.timedelta(hours=24),self.cap,self.pre,self.db); self.assertEqual(r['status'],'audited')
        r=c.audit('1',self.start,self.now,self.cap,self.pre,self.base/'absent'); self.assertEqual(r['status'],'database_error')

if __name__=='__main__': unittest.main()
