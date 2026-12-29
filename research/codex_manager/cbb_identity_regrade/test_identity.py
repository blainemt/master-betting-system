import copy
import importlib.util
import unittest
from pathlib import Path

path = Path(__file__).resolve().parents[2] / 'model_continuous/cbb_identity_grader.py'
spec = importlib.util.spec_from_file_location('grader', path)
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)

def summary(home, away, ha='FSU', aa='TENN'):
    return {'header': {'id':'123', 'competitions':[{'competitors':[
        {'homeAway':'home','team':{'displayName':home, 'abbreviation':ha}},
        {'homeAway':'away','team':{'displayName':away, 'location':'Tennessee' if aa == 'TENN' else '', 'abbreviation':aa}}]}]}}

class IdentityTests(unittest.TestCase):
    def test_frozen_aliases(self):
        for name, full in [('Florida St', 'Florida State Seminoles'), ('Western KY', 'Western Kentucky Hilltoppers'),
                           ('G Washington', 'George Washington Revolutionaries'), ('Abilene Chrstn', 'Abilene Christian Wildcats'),
                           ('SF Austin', 'Stephen F. Austin Lumberjacks')]:
            with self.subTest(name=name): self.assertTrue(g.name_match(name, {'displayName':full}))
    def test_swapped_fails_even_with_ticker(self):
        s=summary('Florida State Seminoles','Tennessee Volunteers')
        row={'game_id':'123','home':'Tennessee','away':'Florida St','ticker':'KXNCAAMBGAME-26DEC01TENNFSU-FSU'}
        self.assertEqual(g.identity_reason(row,s),'swapped_identity_unverified')
    def test_codes_and_wrong_id_and_orientation(self):
        s=summary('Florida State Seminoles','Tennessee Volunteers')
        row={'game_id':'123','home':'unknown one','away':'unknown two','ticker':'KXNCAAMBGAME-26DEC01TENNFSU-FSU'}
        self.assertIsNone(g.identity_reason(row,s))
        self.assertEqual(g.identity_reason(dict(row,game_id='124'),s),'game_identity_mismatch')
        self.assertEqual(g.identity_reason(dict(row,ticker='KXNCAAMBGAME-26DEC01FSUTENN-TENN'),s),'home_identity_unverified')
    def test_not_substring(self):
        self.assertFalse(g.name_match('Florida St', {'displayName':'Florida Atlantic Owls'}))
        self.assertFalse(g.name_match('Florida', {'displayName':'Florida State Seminoles'}))

class GradeIntegrationTests(unittest.TestCase):
    def test_existing_evidence_checks_and_alias(self):
        g.COMMIT_AT='2026-12-01T21:37:19+00:00'
        g.CUTOFF='2026-12-01T21:35:49.684657+00:00'
        g.GAME_DAY='2026-12-01'
        row={'game_id':'123','home':'Florida St','away':'Tennessee','model_p':'0.8', 'model_observed_at':'2026-12-01T21:30:00Z', 'ask_observed_at':'2026-12-01T21:31:00Z', 'tip_pt':'2026-12-01T14:00:00-08:00','ask':'0.7','ticker':'KXNCAAMBGAME-26DEC01TENNFSU-FSU','bucket':'70-90'}
        s=summary('Florida State Seminoles','Tennessee Volunteers')
        comp=s['header']['competitions'][0]
        comp.update(date='2026-12-01T22:00:00Z',status={'type':{'completed':True,'state':'post','name':'STATUS_FINAL'}})
        comp['competitors'][0]['score']='80'; comp['competitors'][1]['score']='75'
        s['plays']=[{'text':'Start game','period':{'number':1},'clock':{'displayValue':'20:00'},'wallclock':'2026-12-01T22:01:00Z'}]
        market={'ticker':row['ticker'],'status':'finalized','result':'yes','yes_sub_title':'Florida State Seminoles','rules_primary':'If Florida State Seminoles wins the Tennessee vs Florida State game...', 'settlement_ts':'2026-12-02T00:30:00Z'}
        self.assertEqual(g.grade(row,s,market)[1],'priced')
        self.assertEqual(g.grade(dict(row,home='Tennessee',away='Florida St'),s,market)[1],'swapped_identity_unverified')
        self.assertEqual(g.grade(row,s,dict(market,result='no'))[1],'market_score_disagree')
        s['plays']=[]
        self.assertEqual(g.grade(row,s,market)[1],'missing_unique_start_play')

if __name__ == '__main__': unittest.main()
