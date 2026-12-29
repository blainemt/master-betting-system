import unittest
from copy import deepcopy
import pandas as pd
import study


def game():
    records=[]
    for i, t in enumerate((2700,1800,900,300),1):
        records.append(dict(play_id=i,game_id='x',home_team='H',away_team='A',season_type='REG',
            week=1,posteam='H' if i%2 else 'A',defteam='A' if i%2 else 'H',game_date='2025-09-01',
            game_seconds_remaining=t,qtr=i,down=1,posteam_score=7,defteam_score=0,
            home_score=21,away_score=14,spread_line=3.0))
    return pd.DataFrame(records)

class StudyTest(unittest.TestCase):
    def test_preplay_team_mapping_and_boundaries(self):
        rows, error=study.make_game(game())
        self.assertIsNone(error)
        self.assertEqual([r['score_diff'] for r in rows],[7,-7,7,-7])
        self.assertEqual([r['home_possession'] for r in rows],[1,0,1,0])
    def test_inconsistent_final_and_clock(self):
        data=game(); data.loc[1,'home_score']=100
        self.assertEqual(study.make_game(data)[1],'missing_or_inconsistent_identity_or_result')
        data=game(); data.loc[2,'game_seconds_remaining']=2000
        self.assertEqual(study.make_game(data)[1],'clock_reversal')
    def test_duplicate_and_tie(self):
        data=game(); data.loc[1,'play_id']=1
        self.assertEqual(study.make_game(data)[1],'duplicate_play_id')
        data=game(); data['home_score']=14
        self.assertEqual(study.make_game(data)[1],'tied_final')
    def test_earlier_week_only(self):
        rows=[]
        for week in range(1,7):
            for i in range(12):
                for r in study.make_game(game())[0]:
                    r.update(game_id=f'{week}-{i}',week=week,home_win=i%2)
                    rows.append(r)
        preds,folds=study.predict(rows)
        changed=deepcopy(rows)
        for r in changed:
            if r['week'] >= 5: r['home_win']=1-r['home_win']
        preds2,_=study.predict(changed)
        p1=[x['clock'] for x in preds[:48]]; p2=[x['clock'] for x in preds2[:48]]
        self.assertEqual(p1,p2)
        self.assertEqual(folds[0]['train_games'],48)

if __name__=='__main__': unittest.main()
