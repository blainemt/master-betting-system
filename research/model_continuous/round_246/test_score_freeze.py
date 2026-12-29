import copy
import unittest
from score_freeze import grade, metrics

class Tests(unittest.TestCase):
    def setUp(self):
        self.row={'game_id':'123','home':'Georgia','away':'Boston College','model_p':'0.8',
                  'model_observed_at':'2026-12-01T21:30:00Z','ask_observed_at':'2026-12-01T21:31:00Z',
                  'tip_pt':'2026-12-01T14:00:00-08:00','ask':'0.7','ticker':'KXNCAAMBGAME-X','bucket':'70-90'}
        self.summary={'header':{'id':'123','competitions':[{'date':'2026-12-01T22:00:00Z','status':{'type':{'completed':True,'state':'post','name':'STATUS_FINAL'}},
            'competitors':[{'homeAway':'home','team':{'displayName':'Georgia'},'score':'80'},
                           {'homeAway':'away','team':{'displayName':'Boston College'},'score':'75'}]}]},
            'plays':[{'text':'Start game','period':{'number':1},'clock':{'displayValue':'20:00'},
                      'wallclock':'2026-12-01T22:01:00Z'}]}
        self.market={'ticker':'KXNCAAMBGAME-X','status':'finalized','result':'yes',
                     'yes_sub_title':'Georgia','rules_primary':'If Georgia wins the Boston College vs Georgia game...',
                     'settlement_ts':'2026-12-02T00:30:00Z'}

    def test_priced_and_unpriced(self):
        score, why=grade(self.row,self.summary,self.market)
        self.assertEqual(why,'priced'); self.assertEqual(score['y'],1)
        m=metrics([score]); self.assertAlmostEqual(m['model_minus_ask_brier'], -0.05)
        self.assertNotIn('brier_ci',m)
        row=dict(self.row,ask=''); self.assertEqual(grade(row,self.summary)[1],'unpriced')

    def test_abstains_on_failed_evidence(self):
        for target, key, value, expected in [('market','result','no','market_score_disagree'),
                ('market','status','active','market_not_terminal_binary'),
                ('market','settlement_ts',None,'settlement_time_unverified'),
                ('market','yes_sub_title','Boston College','market_team_unverified'),
                ('market','rules_primary','incomplete','market_rule_unverified'),
                ('row','model_observed_at','2026-12-01T21:36:00Z','model_after_commit'),
                ('row','away','Wrong','away_identity_unverified')]:
            row,summary,market=copy.deepcopy((self.row,self.summary,self.market))
            {'row':row,'market':market}[target][key]=value
            self.assertEqual(grade(row,summary,market)[1],expected)
        summary=copy.deepcopy(self.summary); summary['plays']=[]
        self.assertEqual(grade(self.row,summary,self.market)[1],'missing_unique_start_play')
        summary=copy.deepcopy(self.summary); summary['header']['competitions'][0]['status']['type']['completed']=False
        self.assertEqual(grade(self.row,summary,self.market)[1],'not_final')

if __name__=='__main__': unittest.main()
