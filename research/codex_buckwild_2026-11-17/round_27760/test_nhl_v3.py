import datetime as dt
import unittest
import nhl_v3

def game(date, a=1, b=2, h=20, v=30):
    return {'date': date, 'homeTeam':{'id':a,'sog':h},'awayTeam':{'id':b,'sog':v}}

class WorkloadTests(unittest.TestCase):
    def test_prior_seven_dates_and_current_day_exclusion(self):
        h=nhl_v3.Workload()
        h.update_day([game('2026-01-01'),game('2026-01-01',3,4,40,50)])
        self.assertEqual(h.features(game('2026-01-08')),[30,1,20,1])
        self.assertEqual(h.features(game('2026-01-09')),[0,0,0,0])
        with self.assertRaises(ValueError): h.features(game('2026-01-01'))
    def test_date_batch_required(self):
        with self.assertRaises(ValueError): nhl_v3.Workload().update_day([game('2026-01-01'),game('2026-01-02')])
if __name__=='__main__': unittest.main()
