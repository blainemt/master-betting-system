import json
import unittest
from datetime import date
import study


class Tests(unittest.TestCase):
    def test_complete_round_robin_and_scores(self):
        games = [{'date':'2021-08-01','team1':'A','team2':'B','score':{'ft':[2,1]}},
                 {'date':'2021-08-08','team1':'B','team2':'A','score':{'ft':[0,0]}}]
        encode = lambda: json.dumps({'matches':games}).encode()
        self.assertEqual(len(study.parse(encode(), '2021-22', 2)), 2)
        games[1]['team1'] = 'A'
        with self.assertRaises(ValueError): study.parse(encode(), '2021-22', 2)
        games[1]['team1'], games[1]['team2'] = 'B', 'A'
        games[1]['score']['ft'] = [True, 0]
        with self.assertRaises(ValueError): study.parse(encode(), '2021-22', 2)

    def test_history_gap(self):
        games = [(date(2022,1,d),'2122','A','B',2,0) for d in range(1,8)]
        obs = study.prior.build_observations(games)
        self.assertEqual(len(obs), 1)
        self.assertEqual(obs[0][0], date(2022,1,7))
        self.assertAlmostEqual(obs[0][2], 6/7)

    def test_fitted_coefficient_is_bounded(self):
        observations = [(date(2022,1,1),'2122',.5,.5,i%2) for i in range(200)]
        theta = study.prior.estimate_theta(observations)
        self.assertTrue(-.9 <= theta <= .9)


if __name__ == '__main__': unittest.main()
