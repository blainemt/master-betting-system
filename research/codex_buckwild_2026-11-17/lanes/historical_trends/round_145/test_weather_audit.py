import json,unittest
from pathlib import Path
from weather_audit import validate
K='2026-12-08T01:15:00Z';R='2026-12-07T22:15:00Z';G='2026-12-07T22:14:00Z';U='2026-12-07T22:13:00Z'
def period(start='2026-12-08T01:00:00Z',end='2026-12-08T02:00:00Z',wind='10 mph'):return {'startTime':start,'endTime':end,'windSpeed':wind}
class GuardTests(unittest.TestCase):
 def v(self,ps=None,k=K,r=R,g=G,u=U):return validate(k,r,g,u,[period()] if ps is None else ps)
 def test_exact_three_hours(self):self.assertTrue(self.v()['valid'])
 def test_one_second_late(self):self.assertEqual(self.v(r='2026-12-07T22:15:01Z')['reason'],'timing')
 def test_future_update(self):self.assertEqual(self.v(u='2026-12-07T22:16:00Z')['reason'],'timing')
 def test_future_generated(self):self.assertEqual(self.v(g='2026-12-07T22:16:00Z')['reason'],'timing')
 def test_start_inclusive(self):self.assertTrue(self.v(ps=[period(start=K)])['valid'])
 def test_end_exclusive(self):self.assertEqual(self.v(ps=[period(end=K)])['reason'],'coverage')
 def test_duplicate_covering(self):self.assertEqual(self.v(ps=[period(),period()])['count'],2)
 def test_bad_interval(self):self.assertEqual(self.v(ps=[period(start='2026-12-08T02:00:00Z',end='2026-12-08T01:00:00Z')])['reason'],'period_order')
 def test_naive_rejected(self):self.assertEqual(self.v(k='2026-12-08T01:15:00')['reason'],'malformed')
 def test_timezone(self):self.assertTrue(self.v(k='2026-12-07T17:15:00-08:00')['valid'])
 def test_threshold_range(self):self.assertEqual(self.v(ps=[period(wind='5 to 10 mph')])['reason'],'wind_threshold_ambiguous')
 def test_calm_range(self):self.assertFalse(self.v(ps=[period(wind='5 to 9 mph')])['forecast_at_least_10_mph'])
 def test_windy_range(self):self.assertTrue(self.v(ps=[period(wind='10 to 15 mph')])['forecast_at_least_10_mph'])
 def test_invalid_unit(self):self.assertEqual(self.v(ps=[period(wind='10 km/h')])['reason'],'wind_format')
 def test_reversed_range(self):self.assertEqual(self.v(ps=[period(wind='15 to 10 mph')])['reason'],'wind_range_order')
 def test_missing_wind(self):self.assertEqual(self.v(ps=[{'startTime':'2026-12-08T01:00:00Z','endTime':'2026-12-08T02:00:00Z'}])['reason'],'wind_missing')
 def test_r144_receipt(self):
  base=Path(__file__).resolve().parent.parent/'round_144';receipt=json.loads((base/'weather_check.json').read_text());data=json.loads((base/'nws_hourly.json').read_text())['properties']
  self.assertEqual(validate(receipt['matches'][0]['kickoff'],receipt['hourly_receipt']['received_utc'],data['generatedAt'],data['updateTime'],data['periods']),{'valid':False,'reason':'coverage','count':0})
if __name__=='__main__':unittest.main(verbosity=2)
