import copy
import unittest
import numpy as np
from model import History,rows_and_state
from predict_today import add_scheduled_rest

def game(gid,date,home,away,hg,ag,hs=30,away_shots=31):
    def team(t,s,shot,goalie): return {'id':t,'abbrev':str(t),'score':s,'sog':shot,'goalies':[{'id':goalie,'starter':True,'saves':27,'sa':30}]}
    return {'id':gid,'date':date,'homeTeam':team(home,hg,hs,home+100),'awayTeam':team(away,ag,away_shots,away+100)}

class NoLookahead(unittest.TestCase):
    def test_outcomes_on_same_and_later_dates_do_not_change_features(self):
        data=[game(2022020001,'2022-10-01',1,2,2,1),game(2022020002,'2022-10-02',1,3,4,1),game(2022020003,'2022-10-02',2,4,3,0),game(2022020004,'2022-10-03',1,4,1,2)]
        changed=copy.deepcopy(data)
        for g in changed[1:]:
            g['homeTeam']['score']=9;g['homeTeam']['sog']=55
            g['homeTeam']['goalies'][0].update(saves=1,sa=30,id=999)
        before,_=rows_and_state(data);after,_=rows_and_state(changed)
        for i in range(3): np.testing.assert_allclose(before[i]['x'],after[i]['x'])
        self.assertNotEqual(before[3]['x'],after[3]['x'])
    def test_tomorrow_rest_uses_schedule_without_outcomes(self):
        s=History(); g=game(2022020001,'2022-10-01',1,2,2,1); s.update_day([g])
        future=game(2022020003,'2022-10-04',1,3,0,0)
        prior=game(2022020002,'2022-10-03',1,4,0,0)
        raw=s.features(future)
        adjusted=add_scheduled_rest(raw,future,'2022-10-04',[(prior,'2022-10-03')],s.last_date)
        self.assertEqual((adjusted[9],adjusted[11]),(1,1))
        self.assertEqual(raw[9],3)

    def test_same_day_state_rejected(self):
        s=History();g=game(2022020001,'2022-10-01',1,2,2,1);s.update_day([g])
        with self.assertRaises(ValueError): s.features(g)
    def test_prior_goalie_only_and_shrinkage(self):
        s=History();g=game(2022020001,'2022-10-01',1,2,2,1);s.update_day([g]); nxt=game(2022020002,'2022-10-02',1,2,9,0)
        nxt['homeTeam']['goalies'][0]['id']=999
        self.assertAlmostEqual(s.features(nxt)[-2],477/530)

if __name__=='__main__': unittest.main()
