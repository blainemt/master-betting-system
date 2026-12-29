import gzip
import json
import tempfile
import unittest
from pathlib import Path

import study


def game(gid, date, goalie, saves, starter=False):
    keep = {'id': 900, 'starter': True, 'saves': 20, 'sa': 22}
    player = {'id': goalie, 'starter': starter, 'saves': saves, 'sa': saves+1}
    return {'id':gid,'date':date,'homeTeam':{'goalies':[keep,player]},'awayTeam':{'goalies':[keep]}}


class Tests(unittest.TestCase):
    def test_strict_history_and_starter_exclusion(self):
        games = [game(2022020001,'2022-10-10',3,12),game(2023020001,'2023-10-10',3,3),game(2023020002,'2023-10-11',4,4,True),game(2024020001,'2024-10-10',3,9)]
        rows, counts = study.prepare(games)
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['prior_n'],1)
        self.assertAlmostEqual(rows[0]['baseline'],.75)
        self.assertAlmostEqual(rows[0]['candidate'],.6)
        self.assertEqual(rows[1]['prior_n'],2)
        self.assertEqual(counts['ambiguous_team'],1)

    def test_duplicate_goalie_dates_rejected_and_future_untouched(self):
        x = [game(2022020001,'2022-10-10',3,12),game(2022020002,'2022-10-10',3,2),game(2023020001,'2023-10-10',3,3)]
        _, counts = study.prepare(x)
        self.assertEqual(counts['duplicate_goalie_date_removed'],2)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'games.gz'
            with gzip.open(path,'wt') as f:
                f.write('[' + json.dumps(x[0],separators=(',',':')) + ',{"id":2025020001,THIS MUST NEVER BE PARSED')
            actual=list(study.historical_games(path))
            self.assertEqual(len(actual),1)

    def test_game_bootstrap_and_holm(self):
        rows=[{'game':str(i//2),'season':2023,'y':i%2,'prior_n':1,'baseline':.75,'candidate':.6} for i in range(120)]
        z=study.analyze(rows)
        self.assertEqual(z['games'],60)
        self.assertTrue(all(0 <= x['holm_p'] <= 1 for x in z['metrics'].values()))
        self.assertEqual(z,study.analyze(rows))

if __name__=='__main__':
    unittest.main()
