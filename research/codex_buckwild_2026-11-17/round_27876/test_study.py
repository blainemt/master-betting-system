import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('study', Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)

class Tests(unittest.TestCase):
    def test_same_date_isolation_and_formula(self):
        warm = [(2019, i, '2020-01-01', '', 'A', 'B', 3, 2, 'REG') for i in range(400)]
        pair = [(2020, 401, '2021-01-01', '', 'A', 'B', 3, 2, 'OT'), (2020, 402, '2021-01-01', '', 'C', 'D', 2, 3, 'REG')]
        later = [(2020, 403, '2021-01-02', '', 'A', 'C', 2, 3, 'REG')]
        rows = s.predict(warm + pair + later)
        self.assertEqual(rows[0][2:4], rows[1][2:4])
        self.assertAlmostEqual(rows[0][2], (10/440)*.5)
        self.assertAlmostEqual(rows[2][3], (11/442)*(11/21))
        self.assertEqual(rows[0][4], 1)

    def test_scores_and_adjustment(self):
        rows = [(1,2020,.1,.2,1,1), (2,2020,.1,.2,0,0), (3,2021,.1,.2,0,1)]
        result = s.score(rows, draws=100)
        self.assertAlmostEqual(result['metrics'][0]['baseline'], (.9**2 + 2*.1**2)/3)
        self.assertAlmostEqual(result['metrics'][0]['candidate'], (.8**2 + 2*.2**2)/3)
        for metric in result['metrics']:
            self.assertGreaterEqual(metric['holm_p'], metric['p_raw'])
            self.assertLessEqual(metric['holm_p'], 1.)

    def test_missing_team_copy_rejected(self):
        import json
        g = {'season':20202021,'gameType':2,'gameState':'OFF','id':1,'gameDate':'2021-01-01','startTimeUTC':'2021-01-01T20:00:00Z','gameOutcome':{'lastPeriodType':'REG'},'homeTeam':{'abbrev':'A','score':3},'awayTeam':{'abbrev':'B','score':2}}
        raw = {(2020,'A'):json.dumps({'games':[g]}).encode()}
        with self.assertRaisesRegex(ValueError,'missing club copies'):
            s.validate(raw, expected={2020:1})

if __name__ == '__main__':
    unittest.main()
