import unittest
from study import predict, score

def g(season, ident, day, home, away, hs, aws, period):
    return (season, ident, day, day+'T12:00:00Z', home, away, hs, aws, period)

class TestStudy(unittest.TestCase):
    def test_day_isolation_and_prior_night(self):
        games = [g(2019,1,'2019-10-01','A','B',4,3,'OT'),
                 g(2019,2,'2019-10-01','C','D',3,2,'REG'),
                 g(2020,3,'2019-10-02','A','C',4,3,'REG'),
                 g(2020,4,'2019-10-02','B','D',1,2,'REG')]
        a = predict(games,min_prior=0)
        self.assertEqual([r[5] for r in a], [1,1])
        self.assertEqual(a[0][2:4],a[1][2:4])
        games[2] = g(2020,3,'2019-10-02','A','C',0,1,'REG')
        b = predict(games,min_prior=0)
        self.assertEqual(a[1],b[1])
    def test_stale_overtime_not_previous_night(self):
        games = [g(2019,1,'2019-10-01','A','B',4,3,'OT'),g(2020,2,'2019-10-03','A','B',4,3,'REG')]
        self.assertEqual(predict(games,min_prior=0)[0][5],0)
    def test_equal_forecasts_tie(self):
        rows = [(1,2020,.5,.5,1,0),(2,2020,.5,.5,0,1)]
        for metric in score(rows)['metrics']:
            self.assertEqual(metric['difference'],0)
            self.assertEqual(metric['holm_p'],1)

if __name__ == '__main__':
    unittest.main()
