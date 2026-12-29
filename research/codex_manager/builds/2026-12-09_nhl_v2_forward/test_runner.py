import datetime as dt, json, unittest
from unittest.mock import patch
import runner
class RunnerTests(unittest.TestCase):
    def test_original_forecasts(self):
        p=json.loads(runner.PARAMS.read_text()); runner.check_dependencies(p)
        for line in (runner.V2/'predictions_2026-12-04.jsonl').read_text().splitlines():
            row=json.loads(line); raw,cal=runner.probability(row['features'],p)
            self.assertAlmostEqual(raw,row['raw_home_win_prob'],places=12); self.assertAlmostEqual(cal,row['home_win_prob'],places=12)
    def test_started_or_duplicate(self):
        now=dt.datetime(2026,12,9,tzinfo=dt.timezone.utc); game={'id':1,'startTimeUTC':'2026-12-09T01:00:00Z','gameState':'FUT'}
        runner.validate_slate([game],now)
        with self.assertRaises(RuntimeError): runner.validate_slate([game,game],now)
        with self.assertRaises(RuntimeError): runner.validate_slate([game],now+dt.timedelta(hours=1))
        with self.assertRaises(RuntimeError): runner.validate_slate([{**game,'gameState':'LIVE'}],now)
    def test_existing_freeze_before_network(self):
        with patch.object(runner.Path,'exists',return_value=True),patch.object(runner,'get') as get:
            with self.assertRaises(FileExistsError): runner.run()
            get.assert_not_called()
if __name__=='__main__': unittest.main()
