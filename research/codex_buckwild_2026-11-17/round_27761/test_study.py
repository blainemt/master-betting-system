import unittest
from study import states, features, seconds, evaluate

def play(clock,home,away,period=2):
    return {'clock':{'displayValue':clock},'homeScore':home,'awayScore':away,'period':{'number':period}}
class TestClockStudy(unittest.TestCase):
    def test_nonanticipation_and_same_clock_order(self):
        p=[play('16:20',50,40),play('16:00',52,40),play('16:00',52,42),play('15:59',55,42),play('16:00',100,0,1)]
        self.assertEqual(states(p)[0],(960,10,960))
    def test_no_cross_period_or_future_only(self):
        self.assertEqual(states([play('15:59',5,2),play('16:01',1,0,1)]),[(720,3,959),(480,3,959),(240,3,959)])
    def test_walk_forward_keeps_games_and_dates_separate(self):
        rows=[]
        for i in range(100):
            base,clock=features(i%2,0,960)
            rows.append({'game_id':i,'date':'2026-11-07','y':i%2,'base':base,'clock':clock})
        for target in (960,720):
            base,clock=features(1,0,target)
            rows.append({'game_id':100,'date':'2026-11-08','y':1,'base':base,'clock':clock})
        result=evaluate(rows)
        self.assertEqual((result['games'],result['snapshots']),(1,2))
        self.assertEqual((result['first_date'],result['last_date']),('2026-11-08','2026-11-08'))
    def test_features_and_invalid_clock(self):
        self.assertIsNone(seconds('10:77'))
        base,clock=features(10,-5,960)
        self.assertEqual(base,[1.,-.5]); self.assertEqual(clock,[1.,-.5,.4,1.,.4,-.2])
if __name__=='__main__':unittest.main()
