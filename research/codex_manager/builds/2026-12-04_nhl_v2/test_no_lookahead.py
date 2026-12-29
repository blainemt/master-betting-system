import copy,datetime as dt, unittest
from model import History,rows_and_state,calibrate_fit,distance

def game(i,date,h,a,hs=3,as_=2):
    def team(t,s):return {'id':t,'abbrev':{1:'BOS',2:'NYR',3:'ANA'}[t],'score':s,'sog':30,'goalies':[]}
    return {'id':i,'date':date,'homeTeam':team(h,hs),'awayTeam':team(a,as_)}
class Tests(unittest.TestCase):
    def test_same_date_results_cannot_change_features(self):
        games=[game(1,'2026-01-01',1,2),game(2,'2026-01-02',1,3),game(3,'2026-01-02',2,3),game(4,'2026-01-03',1,2)]
        changed=copy.deepcopy(games);changed[1]['homeTeam']['score']=99
        a,_=rows_and_state(games);b,_=rows_and_state(changed)
        self.assertEqual(a[1]['x'],b[1]['x']);self.assertEqual(a[2]['x'],b[2]['x']);self.assertNotEqual(a[3]['x'],b[3]['x'])
    def test_future_games_do_not_change_earlier_rows(self):
        g=[game(1,'2026-01-01',1,2),game(2,'2026-01-02',1,3)]
        self.assertEqual(rows_and_state(g)[0],rows_and_state(g+[game(3,'2026-01-03',3,2)])[0][:2])
    def test_no_same_date_state(self):
        s=History();s.update_day([game(1,'2026-01-01',1,2)])
        with self.assertRaises(ValueError):s.features(game(2,'2026-01-01',1,3))
    def test_calibration_needs_prior_oos_history(self):self.assertIsNone(calibrate_fit([]))
    def test_distance(self):self.assertEqual(distance('BOS','BOS'),0);self.assertGreater(distance('BOS','ANA'),3000)
if __name__=='__main__':unittest.main()
