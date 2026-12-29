import unittest
from datetime import date, timedelta
from study import predict, rates, score


class StudyTests(unittest.TestCase):
    def test_weight_order_and_prior(self):
        x = [0, 0, 0, 0, 1]
        baseline, weighted = rates(x)
        self.assertAlmostEqual(baseline, 2/7)
        self.assertGreater(weighted, rates(list(reversed(x)))[1])
        with self.assertRaises(ValueError):
            rates([1, 0])

    def test_two_day_lag_and_same_day_isolation(self):
        start = date(2020, 1, 1)
        rows = [dict(id=str(i), season=2020, day=start+timedelta(days=2*i), home='h', away='a', hg=1, ag=1) for i in range(5)]
        target = dict(id='target', season=2021, day=start+timedelta(days=10), home='h', away='a', hg=1, ag=0)
        rows += [target, dict(target, id='same', hg=0, ag=0)]
        predictions = predict(rows)
        self.assertEqual(len(predictions), 2)
        self.assertEqual(predictions[0][2:4], predictions[1][2:4])
        self.assertAlmostEqual(predictions[0][2], 6/7)
        self.assertEqual(predict(rows[:4] + rows[-2:]), [])

    def test_score_validation(self):
        with self.assertRaises(ValueError):
            score([('id', 2021, .5, .4, 1)] * 100, draws=10)
        with self.assertRaises(ValueError):
            score([(str(i), 2021, .5, .4, 1) for i in range(100)], draws=10)


if __name__ == '__main__':
    unittest.main()
