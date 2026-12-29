import datetime as dt, unittest
from unittest.mock import patch
import no_watch_eval as n, watch

class Watch(unittest.TestCase):
    def setUp(self):
        self.r={'event_id':'game','market_eligible':True,'yes_ask':.90,'yes_bid':.88,'no_ask':.12,'no_bid':.10,'yes_ask_size':1,'no_ask_size':1,'yes_model_p':.91,'no_model_p':.09,'result':'no'}
    def test_both_sides_count(self):
        self.assertEqual(n.roi([self.r],'yes')['hits'],0);self.assertEqual(n.roi([self.r],'no')['hits'],1)
    def test_loss_includes_ask(self):
        result=n.loss([self.r]);self.assertEqual(result['contracts'],1);self.assertIsNotNone(result['ask_logloss'])
    def test_fee_stress(self):
        a=n.roi([self.r],'no');b=n.roi([self.r],'no',.01)
        self.assertEqual(a['contracts'],b['contracts']);self.assertGreater(a['roi'],b['roi'])
    def test_discovery_no_premature_read(self):
        class Before(dt.datetime):
            @classmethod
            def now(cls,tz=None):return cls(2026,11,25,tzinfo=tz)
        with patch.object(n.dt,'datetime',Before),patch.object(watch,'read',side_effect=AssertionError('read')),patch('sys.argv',['no_watch_eval.py','discovery']):
            with self.assertRaises(SystemExit):n.main()
    def test_validation_no_premature_read(self):
        with patch.object(watch,'read',side_effect=AssertionError('read')),patch('sys.argv',['no_watch_eval.py','validation']):
            with self.assertRaises(SystemExit):n.main()
