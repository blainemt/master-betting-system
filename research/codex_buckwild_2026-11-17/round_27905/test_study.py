import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

class TestProtocol(unittest.TestCase):
    def test_history_is_prior_week_and_season(self):
        games=[]
        for week in range(1,6):
            games.append({'id':str(week),'season':2024,'week':week,'date':f'2024-09-{week:02}','home':'H','away':'A','attempts':{'H':20,'A':20},'pa':{'H':week,'A':1},'hits':{'H':int(week==4),'A':0}})
        rows=s.features(games)
        self.assertEqual(len(rows),4)
        home=[x for x in rows if x['id']=='4' and x['x'][0]==1][0]
        self.assertEqual(home['x'][1],1/5)
        self.assertAlmostEqual(home['hurry'],7/62)
        self.assertEqual(home['y'],1)
        games[3]['pa']['H']=19
        self.assertAlmostEqual([x for x in s.features(games) if x['id']=='4' and x['x'][0]==1][0]['hurry'],7/62)
    def test_parser_rejects_missing_yac(self):
        import pandas as pd
        frame=pd.DataFrame([dict(game_id='g',season=2024,season_type='REG',week=1,game_date='2024-09-01',home_team='H',away_team='A',posteam='H',defteam='A',pass_attempt=1,complete_pass=1,yards_after_catch=None,play_action=0)])
        with self.assertRaisesRegex(ValueError,'missing completed pass YAC'): s.parse(frame,2024,min_games=1)
    def test_holm(self):
        self.assertEqual(s.prior.holm([.01,.04]),[.02,.04])
if __name__=='__main__': unittest.main()
