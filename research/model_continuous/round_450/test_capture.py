import json, math, tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from capture import calc_p, matched, valid_pair, write

class CaptureTest(unittest.TestCase):
    def setUp(self):
        self.model=json.loads((Path(__file__).parent/'frozen_model.json').read_text())
        self.t=datetime(2026,12,3,18,tzinfo=timezone.utc)
        self.f={'game_id':1,'game_day':'2026-12-03','start_utc':(self.t+timedelta(hours=2)).isoformat(),'observed_at':self.t.isoformat(),'status':'ok','home_name':'Duke','home_display':'Duke','home_abbr':'DUKE','away_name':'Indiana','away_display':'Indiana','away_abbr':'IND','p_home':0.7,'features':{}}
        self.ms=[{'event_ticker':'KXNCAAMBGAME-26DEC03INDDUKE','ticker':'KXNCAAMBGAME-26DEC03INDDUKE-DUKE','yes_sub_title':'Duke','yes_bid_dollars':'0.60','yes_ask_dollars':'0.65','status':'active','_received_at':(self.t+timedelta(seconds=1)).isoformat()}, {'event_ticker':'KXNCAAMBGAME-26DEC03INDDUKE','ticker':'KXNCAAMBGAME-26DEC03INDDUKE-IND','yes_sub_title':'Indiana','yes_bid_dollars':'0.30','yes_ask_dollars':'0.35','status':'active','_received_at':(self.t+timedelta(seconds=2)).isoformat()}]
    def test_formula_and_missing(self):
        self.assertAlmostEqual(calc_p(self.model,self.model['mean']),1/(1+math.exp(-self.model['intercept'])))
        with self.assertRaises(ValueError): calc_p(self.model,[float('nan')]*6)
    def test_exact_side_and_per_page_time(self):
        rows,_=matched(self.ms,[self.f]); self.assertEqual(len(rows),2)
        self.assertAlmostEqual(rows[0]['model_p'],.7); self.assertAlmostEqual(rows[1]['model_p'],.3)
        self.assertNotEqual(rows[0]['ask_at'],rows[1]['ask_at'])
    def test_no_ambiguous_game_or_wrong_team(self):
        rows,_=matched(self.ms,[self.f,dict(self.f,game_id=2)]); self.assertEqual(rows,[])
        self.ms[1]['yes_sub_title']='Iowa'; rows,_=matched(self.ms,[self.f]); self.assertEqual(rows,[])
    def test_late_and_invalid(self):
        self.assertFalse(valid_pair(self.t,self.t,self.t,0.4,0.5))
        self.assertFalse(valid_pair(self.t,self.t-timedelta(seconds=1),self.t+timedelta(seconds=1),.4,.5))
        self.ms[0]['yes_ask_dollars']='0.20'; rows,_=matched(self.ms,[self.f]); self.assertEqual(len(rows),1)
    def test_immutable_run_file(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'record.json'; write(p,{'x':1})
            with self.assertRaises(FileExistsError): write(p,{'x':2})
            self.assertEqual(json.loads(p.read_text()),{'x':1})
    def test_excluded_forecast(self):
        self.f['status']='excluded'; rows,_=matched(self.ms,[self.f]); self.assertEqual(rows,[])
if __name__=='__main__': unittest.main()
