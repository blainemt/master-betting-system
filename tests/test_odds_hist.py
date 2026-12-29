import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from odds_hist.pull import Client, StopBudget, database, parse


class Response(io.BytesIO):
    def __init__(self, data, last=10, remaining=100, used=10, status=200):
        super().__init__(json.dumps(data).encode())
        self.headers = {'x-requests-last':str(last),'x-requests-remaining':str(remaining),'x-requests-used':str(used)}
        self.status = status
    def getcode(self):
        return self.status


def fixture():
    return {'timestamp':'2024-10-22T23:25:00Z','data':{'id':'game','commence_time':'2024-10-22T23:30:00Z','home_team':'A','away_team':'B','bookmakers':[{'key':'book','markets':[{'key':'player_points','outcomes':[{'name':'Over','description':'Player','point':20.5,'price':-110},{'name':'Under','description':'Player','point':20.5,'price':-105}]}]}]}}


class OddsHistTests(unittest.TestCase):
    """Stdlib fixtures keep these offline tests in unittest discovery."""
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp_path=Path(folder.name)

    def setenv(self,key,value):
        self.enterContext(patch.dict(os.environ,{key:value}))

    def delenv(self,key):
        before=dict(os.environ)
        os.environ.pop(key,None)
        self.addCleanup(lambda: (os.environ.clear(),os.environ.update(before)))

    def setattr(self,obj,key,value):
        self.enterContext(patch.object(obj,key,value))

    def test_budget_cache_and_parse(self):
        tmp_path=self.tmp_path;monkeypatch=self
        monkeypatch.setenv('ODDS_API_KEY','secret')
        db = database(tmp_path)
        calls = []
        def http(url,**kw):
            calls.append(url)
            return Response(fixture())
        c = Client(tmp_path,db,10,35,http)
        p = c.get('basketball_nba','/game/odds',{'date':'x','markets':'player_points'},10)
        parse(db,'basketball_nba',p)
        parse(db,'basketball_nba',p)
        assert db.execute('SELECT line,over_price,under_price FROM prop_lines').fetchall() == [(20.5,-110,-105)]
        assert c.get('basketball_nba','/game/odds',{'markets':'player_points','date':'x'},10) == p
        with self.assertRaises(StopBudget):
            c.get('basketball_nba','/other/odds',{},10)
        assert len(calls)==1
        assert db.execute('SELECT cost FROM ledger').fetchall()==[(10,)]
        assert 'secret' not in db.execute('SELECT endpoint FROM ledger').fetchone()[0]


    def test_floor_and_upgrade_and_used_delta(self):
        tmp_path=self.tmp_path;monkeypatch=self
        monkeypatch.setenv('ODDS_API_KEY','secret')
        answers = iter([Response({},1,45,10),Response({},10,100000,20),Response({},10,99985,35)])
        c=Client(tmp_path,database(tmp_path),26,35,lambda *a,**k:next(answers))
        c.get('nba','',{'date':'a'},1)
        c.get('nba','',{'date':'b'},10)
        with self.assertRaisesRegex(StopBudget, 'unexpected'):
            c.get('nba','',{'date':'c'},10)
        assert c.spent==26
        assert c.remaining==99985
        with self.assertRaises(StopBudget): c.get('nba','',{'date':'d'},1)
        c.remaining=35
        c.cap=100
        with self.assertRaises(StopBudget): c.get('nba','',{'date':'e'},1)


    def test_401_logged_no_retry(self):
        tmp_path=self.tmp_path;monkeypatch=self
        monkeypatch.setenv('ODDS_API_KEY','secret')
        db=database(tmp_path)
        c=Client(tmp_path,db,20,0,lambda *a,**k:Response({'message':'no'},0,100,0,401))
        with self.assertRaisesRegex(RuntimeError,'401'): c.get('nba','',{},1)
        assert db.execute('SELECT status FROM ledger').fetchone()==(401,)
        assert not list(tmp_path.glob('raw/**/*.json'))


    def test_persistent_allocation_guard(self):
        tmp_path=self.tmp_path;monkeypatch=self
        monkeypatch.setenv('ODDS_API_KEY','secret')
        db=database(tmp_path)
        c=Client(tmp_path,db,100,0,lambda *a,**k:Response({},10,99990,10),run_set='set',sport_cap=10,set_cap=15)
        c.get('nba','/g/odds',{},10)
        # A new process/run cannot reset either cumulative guard.
        c2=Client(tmp_path,db,100,0,lambda *a,**k:self.fail('must not call'),run_set='set',sport_cap=10,set_cap=15)
        with self.assertRaisesRegex(StopBudget,'sport'):c2.get('nba','/h/odds',{},1)
        with self.assertRaisesRegex(StopBudget,'run-set'):c2.get('nfl','/h/odds',{},10)


    def test_404_is_cached_and_not_repaid(self):
        tmp_path=self.tmp_path;monkeypatch=self
        from odds_hist.pull import MissingEvent
        monkeypatch.setenv('ODDS_API_KEY','secret')
        calls=[]
        def http(*a,**k):
            calls.append(1)
            return Response({'error_code':'EVENT_NOT_FOUND'},0,100,0,404)
        db=database(tmp_path);c=Client(tmp_path,db,10,0,http)
        for _ in range(2):
            with self.assertRaises(MissingEvent):c.get('nba','/g/odds',{},10)
        assert len(calls)==1
        assert db.execute('SELECT count(*) FROM ledger').fetchone()[0]==1


    def test_eval_math_and_bh(self):
        tmp_path=self.tmp_path;monkeypatch=self
        from odds_hist.eval import devig, wilson, calibration, paper, norm
        from odds_hist.report import bh
        assert devig(-110,-110)==.5
        assert wilson(5,10)[0]<.5<wilson(5,10)[1]
        assert norm('José Alvarado Jr.')==norm('Jose Alvarado')
        for actual,expected in zip(bh([.01,.04,.03]),[.03,.04,.04]):self.assertAlmostEqual(actual,expected)
        r=dict(event_id='e',y=1,market_p=.5,model_p=.6,over_decimal=2.,under_decimal=2.,actual_over_decimal=1.9,actual_under_decimal=1.9)
        assert calibration([r])['brier']==.25
        self.assertAlmostEqual(paper([r],.05)['roi'],.9)
        assert paper([r],.2)['n']==0


    def test_join_groups_strikes_and_excludes_push(self):
        tmp_path=self.tmp_path;monkeypatch=self
        from odds_hist import eval as ev
        db=database(tmp_path)
        d=fixture();parse(db,'basketball_nba',d)
        d['data']['bookmakers'][0]['key']='other'
        d['data']['bookmakers'][0]['markets'][0]['outcomes'][0]['point']=21.
        d['data']['bookmakers'][0]['markets'][0]['outcomes'][1]['point']=21.
        parse(db,'basketball_nba',d)
        monkeypatch.setattr(ev,'outcomes',lambda *a:[dict(name='Player',gid='espn',pid='p',date='2024-10-22',start='2024-10-22T23:30:00Z',points=21)])
        rows,modal,cov=ev.contracts(db,tmp_path,'basketball_nba',['player_points'])
        assert len(rows)==1 and rows[0]['line']==20.5
        assert cov['pushes']==1 and cov['match_rate']==1
        assert len(modal)==1


    def test_transport_failure_reserves_possible_charge(self):
        tmp_path=self.tmp_path;monkeypatch=self
        from urllib.error import URLError
        monkeypatch.setenv('ODDS_API_KEY','never-print-this')
        def fail(*a,**kw):raise URLError('sensitive URL must not escape')
        db=database(tmp_path);c=Client(tmp_path,db,10,0,fail)
        with self.assertRaisesRegex(RuntimeError,'potential cost reserved') as exc:
            c.get('nba','/g/odds',{},10)
        assert 'sensitive' not in str(exc.exception)
        assert c.spent==10
        assert db.execute('SELECT cost,status FROM ledger').fetchone()==(10,0)
        with self.assertRaises(StopBudget):c.get('nba','/h/odds',{},10)


    def test_cache_replay_new_run_without_key(self):
        tmp_path=self.tmp_path;monkeypatch=self
        monkeypatch.setenv('ODDS_API_KEY','secret')
        db=database(tmp_path)
        Client(tmp_path,db,10,0,lambda *a,**kw:Response(fixture())).get('nba','/g/odds',{},10)
        monkeypatch.delenv('ODDS_API_KEY')
        c=Client(tmp_path,db,0,1000,lambda *a,**kw:self.fail('cached replay must not pay'))
        parse(db,'nba',c.get('nba','/g/odds',{},10))
        assert c.spent==0
        assert db.execute('SELECT COUNT(*) FROM prop_lines').fetchone()==(1,)


    def test_alias_books_merge_into_one_player_consensus(self):
        tmp_path=self.tmp_path;monkeypatch=self
        from odds_hist import eval as ev
        db=database(tmp_path)
        d=fixture();book=d['data']['bookmakers'][0]
        template=book['markets'][0]['outcomes']
        import copy
        book['markets'][0]['outcomes']=[]
        for name in ('John Smith','Mark Jones'):
            for o in template:
                x=dict(o,description=name);book['markets'][0]['outcomes'].append(x)
        parse(db,'basketball_nba',d)
        other=copy.deepcopy(d);other['data']['bookmakers'][0]['key']='other'
        for o in other['data']['bookmakers'][0]['markets'][0]['outcomes']:
            if o['description']=='John Smith':o['description']='J. Smith'
        parse(db,'basketball_nba',other)
        actual=[dict(name=name,gid='espn',pid=str(i),date='2024-10-22',start='2024-10-22T23:30:00Z',points=21) for i,name in enumerate(('John Smith','Mark Jones'))]
        monkeypatch.setattr(ev,'outcomes',lambda *a:actual)
        rows,modal,cov=ev.contracts(db,tmp_path,'basketball_nba',['player_points'])
        assert len(rows)==2 and len(modal)==2
        assert all(r['books']==2 for r in rows)
        assert cov['match_rate']==1


    def test_modal_push_does_not_select_another_strike(self):
        tmp_path=self.tmp_path;monkeypatch=self
        from odds_hist import eval as ev
        db=database(tmp_path)
        for book,line in [('a',21.),('b',21.),('c',20.5)]:
            d=fixture();d['data']['bookmakers'][0]['key']=book
            for o in d['data']['bookmakers'][0]['markets'][0]['outcomes']:o['point']=line
            parse(db,'basketball_nba',d)
        monkeypatch.setattr(ev,'outcomes',lambda *a:[dict(name='Player',gid='espn',pid='p',date='2024-10-22',start='2024-10-22T23:30:00Z',points=21)])
        rows,modal,cov=ev.contracts(db,tmp_path,'basketball_nba',['player_points'])
        assert len(rows)==1 and rows[0]['line']==20.5
        assert cov['pushes']==1
        assert modal==[]


    def test_continuous_yard_cdf_not_count_rounded(self):
        tmp_path=self.tmp_path;monkeypatch=self
        import numpy as np
        from odds_hist.models import probability
        class CDF:
            def sf(self,line,mu):return np.maximum(0,1-np.asarray(line)/100)
        self.assertAlmostEqual(probability(CDF(),np.array([20.5]),np.array([30]),False)[0],.795)


    def test_changed_start_cannot_score_inplay_prices(self):
        tmp_path=self.tmp_path;monkeypatch=self
        from odds_hist import eval as ev
        db=database(tmp_path);d=fixture();d['timestamp']='2024-10-22T23:30:39Z'
        parse(db,'basketball_nba',d)
        monkeypatch.setattr(ev,'outcomes',lambda *a:[])
        rows,modal,cov=ev.contracts(db,tmp_path,'basketball_nba',['player_points'])
        assert rows==[] and modal==[]
        assert cov['excluded_unsafe_rows']==1 and cov['excluded_unsafe_events']==1


    def test_sample_cli_refresh_and_resume_never_repays(self):
        tmp_path=self.tmp_path;monkeypatch=self
        from argparse import Namespace
        from urllib.parse import urlparse,parse_qs
        from odds_hist import pull as ph
        import copy
        monkeypatch.setenv('MB_DATA_DIR',str(tmp_path/'data'))
        monkeypatch.setenv('ODDS_API_KEY','secret')
        calls=[];used=0
        events=[]
        for day in (22,23):
            e=copy.deepcopy(fixture()['data']);e['id']='g'+str(day);e['commence_time']=f'2024-10-{day}T23:30:00Z';events.append(e)
        def http(url,**kw):
            nonlocal used
            calls.append(url);u=urlparse(url);q=parse_qs(u.query)
            if u.path.endswith('/events'):
                last=1;payload={'timestamp':q['date'][0],'data':events}
            else:
                last=10;e=next(x for x in events if '/'+x['id']+'/' in u.path)
                payload={'timestamp':q['date'][0],'data':e}
            used+=last
            return Response(payload,last,100000-used,used)
        monkeypatch.setattr(ph,'urlopen',http)
        args=Namespace(sport='basketball_nba',season='2024-25',markets='player_points',start_date='2024-10-22',end_date='2024-10-23',sample_games=2,max_spend=22,floor=35,dry_run=False,schedule_dates=False,refresh_listings=True,key_file=None,run_set=None,sport_cap=None,set_cap=None,limit_games=None)
        ph.pull(args)
        assert len(calls)==4 and used==22
        monkeypatch.delenv('ODDS_API_KEY')
        ph.pull(args)
        assert len(calls)==4
        c=database(tmp_path/'data')
        assert c.execute('SELECT count(*),sum(cost) FROM ledger').fetchone()==(4,22)
        assert c.execute('SELECT count(*) FROM prop_lines').fetchone()==(2,)


    def test_compact_nhl_box_regular_type_and_outcome(self):
        tmp_path=self.tmp_path;monkeypatch=self
        from odds_hist.pull import nhl_regular
        from odds_hist.eval import outcomes
        assert nhl_regular({'id':2024021081})
        assert not nhl_regular({'id':2024030101})
        folder=tmp_path/'raw/nhl_box';folder.mkdir(parents=True)
        (tmp_path/'raw/nhl_names.json').write_text(json.dumps({'123':'Player Name'}))
        box=dict(id=2024021081,gameState='OFF',gameDate='2025-03-18',startTimeUTC='2025-03-18T23:00:00Z',playerByGameStats={'homeTeam':{'forwards':[dict(playerId=123,toi='10:00',sog=2,points=1)]}})
        (folder/'2024021081.json').write_text(json.dumps(box))
        rows=outcomes(tmp_path,'nhl')
        assert len(rows)==1 and rows[0]['points']==1 and rows[0]['sog']==2
