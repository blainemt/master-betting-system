import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from models.lab.vacated import allocation, rotation, panel, snapshot_status, runtime_delta
from recorder.storage import connect, insert

class VacatedTests(unittest.TestCase):
    def test_conservation_and_overlap(self):
        a=dict(pid='a',position='G',minutes=20);b=dict(pid='b',position='C',minutes=20);missing=dict(position='G',minutes=30)
        self.assertAlmostEqual(allocation(a,[a,b],missing,'minutes'),20)
        self.assertAlmostEqual(sum(allocation(x,[a,b],missing,'minutes') for x in [a,b]),30)

    def test_rotation(self):
        h=[dict(gid=str(i),minutes=20) for i in range(3)]
        self.assertTrue(rotation(h,['0','1','2'],'minutes',15))
        self.assertFalse(rotation(h,['2','3','4','5','6'],'minutes',15))

    def test_no_current_numeric_leakage(self):
        rows=[]
        for i in range(7):
            for p in ['a','b','c']:
                if i==6 and p=='c':continue
                rows.append(dict(date='2024-01-0'+str(i+1),gid=str(i),pid=p,team='T',position='G',minutes=20,usage=10,fga=8,tpa=3,assists=2,rebounds=3,points=10,threes=1,pra=15,starter=1))
        before=panel(rows,'nba');rows[-1]['points']=9999;rows[-1]['minutes']=9999;rows[-1]['position']='C';after=panel(rows,'nba')
        self.assertEqual(before.to_json(),after.to_json())
        self.assertEqual(before.iloc[0]['date'],'2024-01-04')
        self.assertEqual(before.iloc[-1]['vac_minutes'],20)

    def test_status_and_staleness(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'snap.db';c=connect(p);now=datetime(2026,10,21,12,tzinfo=timezone.utc)
            roster=[]
            for i,status in enumerate(['Out','Doubtful','Questionable','Active']):
                roster.append(dict(pid=str(i),name='Player '+str(i),team='T'))
                insert(c,'injury_snapshot',league='nba',team='T',player='Player '+str(i),status=status,fetched_at=now.isoformat(),source='test',slot='x')
            c.commit();c.close()
            s=snapshot_status('nba',roster,now,p)
            self.assertEqual(s['absent'],['0','1']);self.assertEqual(s['questionable'],['2'])
            self.assertEqual(snapshot_status('nba',roster,now+timedelta(hours=13),p)['absent'],[])
            self.assertTrue(snapshot_status('nba',roster,now+timedelta(hours=13),p)['flags'])
            self.assertEqual(snapshot_status('nba',roster,now,Path(td)/'missing')['absent'],[])

    def test_rejected_unchanged(self):
        self.assertEqual(runtime_delta('nba','x',{'x':999},{'absent':['a'],'flags':[]},{'status':'rejected'}),0)
        artifact=dict(status='kept',columns=['x'],center=[0],scale=[1],coefficients=[2])
        self.assertEqual(runtime_delta('nba','x',{'x':3},{'absent':[],'flags':[]},artifact),0)
        self.assertEqual(runtime_delta('nba','x',{'x':3},{'absent':['a'],'flags':[]},artifact),6)

    def test_daily_rejected_and_stale_keep_means(self):
        import numpy as np
        from models.lab.vacated import adjust_daily
        class Model:
            family='unmatched'
            train_max_date='2024-01-01'
        context=dict(status=dict(absent=[],flags=['vacated: snapshots missing/stale (>12h)']),features={},roster=[])
        original=np.array([10.,20.])
        result,meta=adjust_daily(Model(),original,'nba','rejected_test','2026-10-21',context,['1','2'])
        np.testing.assert_array_equal(result,original)
        self.assertEqual(meta[0]['vacated_adj'],0)
        self.assertIn('snapshots missing/stale',meta[0]['flags'][0])

    def test_latest_status_and_full_team_alias(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'s.db';c=connect(p);now=datetime(2026,10,21,12,tzinfo=timezone.utc)
            for i,status in enumerate(['Out','Questionable']):
                insert(c,'injury_snapshot',league='nba',team='LosAngelesLakers',player='One Player',status=status,fetched_at=(now-timedelta(minutes=1-i)).isoformat(),source='x',slot=str(i))
            c.commit();c.close()
            s=snapshot_status('nba',[dict(pid='1',name='One Player',team='LAL',team_name='Los Angeles Lakers')],now,p)
            self.assertEqual(s['absent'],[]);self.assertEqual(s['questionable'],['1'])

    def test_daily_kept_and_cutoff_guard(self):
        import json
        import numpy as np
        from unittest.mock import patch
        from models.lab import vacated
        class Model:
            family='test'
            train_max_date='2024-01-01'
        artifact=dict(status='kept',columns=['alloc_minutes'],center=[0],scale=[1],coefficients=[.5],intercept=1.,train_max_date='2024-01-01',base_family='test',base_train_max_date='2024-01-01')
        context=dict(status=dict(absent=['b'],flags=[]),features={'a':dict(count=1,alloc_minutes=4,absent_ids=['b'])},roster=[dict(pid='b',name='Absent Teammate')])
        with tempfile.TemporaryDirectory() as td, patch.object(vacated,'ROOT',Path(td)):
            folder=Path(td)/'models/lab/artifacts';folder.mkdir(parents=True)
            (folder/'vacated_nba_player_points.json').write_text(json.dumps(artifact))
            means,meta=vacated.adjust_daily(Model(),np.array([10.]),'nba','player_points','2024-01-02',context,['a'])
            self.assertEqual(means[0],13.);self.assertEqual(meta[0]['vacated_adj'],3.)
            self.assertIn('Absent Teammate',meta[0]['flags'][0])
            means,meta=vacated.adjust_daily(Model(),np.array([10.]),'nba','player_points','2024-01-01',context,['a'])
            self.assertEqual(means[0],10.)

    def test_no_snapshot_does_not_load_history(self):
        from unittest.mock import patch
        from models.lab import vacated
        with patch.object(vacated,'snapshot_status',return_value=dict(absent=[],questionable=[],flags=['vacated: snapshots missing/stale (>12h)'])), patch.object(vacated,'raw',side_effect=AssertionError('should not load')):
            self.assertEqual(vacated.prepare_daily('nba',[],'2026-10-21')['features'],{})
