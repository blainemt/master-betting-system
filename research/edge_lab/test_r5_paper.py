"""Research-only regression checks for paper integrity and immutable entries."""
import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import r5_paper as paper

class PaperTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.out=self.root/'paper'; self.out.mkdir()
        raw=self.root/'data/raw'; raw.mkdir(parents=True)
        self.at=datetime(2030,10,30,1,tzinfo=timezone.utc); start=self.at+timedelta(hours=1)
        schedule=raw/'schedule.json'; roster=raw/'CGY_2030.json'
        schedule.write_text(json.dumps(dict(gameWeek=[dict(games=[dict(id=2030020123,gameType=2,startTimeUTC=start.isoformat(),homeTeam=dict(abbrev='CGY',placeName={'default':'Calgary'},commonName={'default':'Flames'}),awayTeam=dict(abbrev='NYR',placeName={'default':'New York'},commonName={'default':'Rangers'}))])])))
        roster.write_text(json.dumps(dict(forwards=[dict(id=123,firstName={'default':'Test'},lastName={'default':'Player'})])))
        quotes=[dict(event_id='event',player='Test Player',sport='icehockey_nhl',commence_time=start.isoformat(),home_team='Calgary Flames',away_team='New York Rangers',book=book,market=market,line=line,over_price=-110,under_price=-110,snapshot_ts=self.at.isoformat()) for book in ['bookA','bookB'] for market,line in [('player_points',1.5),('player_shots_on_goal',2.5)]]
        self.receipt=dict(event_id='event',gid='2030020123',pid='123',player='Test Player',commence_time=start.isoformat(),identity_source=str(roster),regular_source=str(schedule),quotes=quotes)
        self.model=json.loads((paper.PAPER/'frozen_model.json').read_text())
        self.inputs=self.root/'receipts.json'; self.inputs.write_text(json.dumps([self.receipt]))
        for target,value in [('PAPER',self.out),('now',lambda:self.at),('frozen',lambda:self.model)]:
            patcher=patch.object(paper,target,value); patcher.start(); self.addCleanup(patcher.stop)
        patcher=patch.object(paper.r5,'ROOT',self.root); patcher.start(); self.addCleanup(patcher.stop)

    def test_disabled_does_not_read_input_or_write_ledger(self):
        self.assertEqual(paper.capture(Path('/does/not/exist'))['status'],'DISABLED')
        self.assertFalse((self.out/'ledger.json').exists())

    def test_first_forecast_immutable_and_grade_is_idempotent(self):
        self.assertEqual(paper.capture(self.inputs,True)['added'],1)
        before=(self.out/'ledger.json').read_bytes()
        changed=copy.deepcopy(self.receipt); changed['quotes'][0]['under_price']=-200
        self.inputs.write_text(json.dumps([changed]))
        self.assertEqual(paper.capture(self.inputs,True)['added'],0)
        self.assertEqual(before,(self.out/'ledger.json').read_bytes())
        self.at+=timedelta(hours=4)
        with patch.object(paper.r5,'safe_outcomes',return_value=[]):
            self.assertEqual(paper.grade()['new_grades'],0)
        with patch.object(paper.r5,'safe_outcomes',return_value=[dict(gid='2030020123',pid='123',points=0)]):
            self.assertEqual(paper.grade()['new_grades'],1)
            graded=(self.out/'grades.json').read_bytes()
            self.assertEqual(paper.grade()['new_grades'],0)
            self.assertEqual(graded,(self.out/'grades.json').read_bytes())
        self.assertEqual(before,(self.out/'ledger.json').read_bytes())

    def test_future_only_rejects_started_or_pre_registration(self):
        self.at+=timedelta(hours=2)
        with self.assertRaises(ValueError): paper.capture(self.inputs,True)
        self.assertFalse((self.out/'ledger.json').exists())

    def test_wrong_identity_aborts_entire_batch(self):
        bad=copy.deepcopy(self.receipt); bad['pid']='999'
        self.inputs.write_text(json.dumps([self.receipt,bad]))
        with self.assertRaises(ValueError): paper.capture(self.inputs,True)
        self.assertFalse((self.out/'ledger.json').exists())

    def test_unsynchronized_or_stale_quotes_abstain(self):
        bad=copy.deepcopy(self.receipt)
        bad['quotes'][1]['snapshot_ts']=(self.at-timedelta(seconds=1)).isoformat()
        self.assertIsNone(paper.entry(bad,self.model,self.at))
        self.assertIsNone(paper.entry(self.receipt,self.model,self.at+timedelta(minutes=6)))

    def test_frozen_predictor_matches_historical_r5_forecasts(self):
        import csv,math
        rows=csv.DictReader((Path(__file__).resolve().parent/'r5_predictions.csv').open())
        for r in rows:
            if r['hypothesis']!='R5-03': continue
            f=[math.log(float(r['line'])+.5),math.log((float(r['aux_line'])+.5)/(float(r['line'])+.5)),float(paper.logit(float(r['aux_p0'])))]
            self.assertAlmostEqual(paper.predict(self.model['candidatefit'],f,float(r['p0'])),float(r['candidate']),places=12)

if __name__=='__main__': unittest.main()
