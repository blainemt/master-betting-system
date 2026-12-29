import unittest
import study


def game(i, year, date, home, away, kind='REG'):
    return (year, i, date, date+'T12:00:00Z', 'A', 'B', home, away, kind)


class StudyTests(unittest.TestCase):
    def test_wedge_and_reconstruction(self):
        self.assertEqual(study.outcomes(game(1,2020,'2020-01-01',4,3,'OT')), (1,1,1))
        self.assertEqual(study.outcomes(game(1,2020,'2020-01-01',4,3,'SO')), (1,1,1))
        self.assertEqual(study.outcomes(game(1,2020,'2020-01-01',4,3,'REG')), (0,1,0))
        self.assertEqual(study.outcomes(game(1,2020,'2020-01-01',3,2,'OT')), (1,0,0))
        with self.assertRaises(ValueError):
            study.outcomes(game(1,2020,'2020-01-01',4,2,'OT'))

    def test_same_date_isolation(self):
        games = [game(1,2019,'2019-01-01',4,3,'OT'), game(2,2020,'2020-01-01',4,3,'OT'), game(3,2020,'2020-01-01',4,2), game(4,2020,'2020-01-02',4,3,'OT')]
        rows = study.predict(games, min_prior=1)
        self.assertEqual(rows[0][2:4], rows[1][2:4])
        self.assertAlmostEqual(rows[0][3], 3.5/41)
        self.assertAlmostEqual(rows[2][3], 4.5/43)

    def test_metrics_and_holm(self):
        rows = [(1,2020,.25,.5,1,1,1),(2,2020,.25,.5,0,0,1)]
        result = study.score(rows)
        self.assertEqual(result['n'],2)
        self.assertAlmostEqual(result['metrics'][0]['candidate'],.25)
        self.assertAlmostEqual(result['metrics'][0]['baseline'],.3125)
        self.assertTrue(all(m['p_raw'] <= m['holm_p'] <= 1 for m in result['metrics']))


if __name__ == '__main__':
    unittest.main()
