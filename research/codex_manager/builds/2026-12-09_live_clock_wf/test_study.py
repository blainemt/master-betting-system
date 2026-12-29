import unittest
import pandas as pd
from study import states,training_rows

class TestNoLookahead(unittest.TestCase):
    def test_game_date_and_completion_excluded(self):
        df=pd.DataFrame([{'game_id':'old','date':'2026-11-08','final_time':pd.Timestamp('2026-11-08T23:00Z')},{'game_id':'late','date':'2026-11-08','final_time':pd.Timestamp('2026-11-09T01:00Z')},{'game_id':'same','date':'2026-11-09','final_time':pd.Timestamp('2026-11-08T23:00Z')},{'game_id':'future','date':'2026-11-10','final_time':pd.Timestamp('2026-11-08T23:00Z')}])
        self.assertEqual(list(training_rows(df,'2026-11-09').game_id),['old'])
    def test_state_never_after_target_or_cross_period(self):
        def p(period,clock,h):return {'period':{'number':period},'clock':{'displayValue':clock},'homeScore':h,'awayScore':0}
        seq=[p(1,'16:00',99),p(2,'16:30',10),p(2,'16:01',11),p(2,'15:59',50)]
        self.assertEqual(states(seq)[0],(960,961,11))
    def test_no_prior_state_not_backfilled(self):
        self.assertEqual(states([{'period':{'number':2},'clock':{'displayValue':'15:59'},'homeScore':1,'awayScore':0}])[0][0],720)
if __name__=='__main__':unittest.main()
