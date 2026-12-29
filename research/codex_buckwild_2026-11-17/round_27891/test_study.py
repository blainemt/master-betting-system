import unittest
from datetime import date
from study import forecast

class ForecastTests(unittest.TestCase):
    def test_trailing_not_leader_scoring(self):
        warm=[(date(2022,1,1),'2021-22',str(i),'x',1,0,1,1) for i in range(100)]
        test=[(date(2023,8,1),'2023-24','a','b',1,0,2,0),
              (date(2023,8,1),'2023-24','c','d',0,2,1,2)]
        out=forecast(warm+test)
        self.assertEqual([r[3] for r in out],[0,1])
        self.assertEqual(out[0][4],out[1][4])
        self.assertEqual(out[0][4],110/120)
    def test_same_day_does_not_update(self):
        warm=[(date(2022,1,1),'2021-22',str(i),'x',1,0,1,1) for i in range(100)]
        test=[(date(2023,8,1),'2023-24','a','b',1,0,2,0),
              (date(2023,8,1),'2023-24','c','d',1,0,1,1)]
        out=forecast(warm+test)
        self.assertEqual(out[0][4:],out[1][4:])
    def test_tied_halftime_excluded(self):
        self.assertEqual(forecast([(date(2023,8,1),'2023-24','a','b',0,0,1,0)]),[])

if __name__=='__main__': unittest.main()
