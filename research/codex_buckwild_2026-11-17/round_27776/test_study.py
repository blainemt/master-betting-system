import unittest
from study import prepare, joint
from scipy.stats import multivariate_normal, norm


def game(i, day, saves, goals):
    return {'id':2022020000+i, 'date':day, 'homeTeam':{'goalies':[{'id':1,'starter':True,'saves':saves,'sa':saves+goals}]},
            'awayTeam':{'goalies':[{'id':2,'starter':True,'saves':1,'sa':1}]}}

class TestStudy(unittest.TestCase):
    def test_copula(self):
        base, cand = joint([.4],[.6])
        expect = multivariate_normal.cdf([norm.ppf(.4),norm.ppf(.6)], mean=[0,0], cov=[[1,.15],[.15,1]])
        self.assertAlmostEqual(base[0], .24)
        self.assertAlmostEqual(cand[0], expect, places=6)

    def test_previous_starts_and_duplicate_day(self):
        games = [game(i+1, f'2022-10-{i+1:02d}', 25, 3) for i in range(8)]
        test = game(99,'2023-10-02', 0, 0)
        test['id'] = 2023020099
        rows, _ = prepare(games+[test])
        home = next(x for x in rows if x['goalie']==1)
        self.assertEqual(home['p_saves'], .9)
        self.assertEqual(home['p_goals'], .9)
        dup = game(100, '2023-10-02', 50, 5)
        dup['id'] = 2023020100
        rows, counts = prepare(games+[test,dup])
        self.assertFalse(rows)
        self.assertEqual(counts['duplicate_goalie_day_rows_removed'],4)

if __name__ == '__main__':
    unittest.main()
