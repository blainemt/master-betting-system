import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('grader', ROOT / 'research/model_continuous/cbb_identity_grader.py')
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

class MarketIdentityTest(unittest.TestCase):
    def setUp(self):
        self.home = {'location': 'Colorado State', 'displayName': 'Colorado State Rams', 'abbreviation': 'CSU'}
        self.away = {'location': 'Norfolk State', 'displayName': 'Norfolk State Spartans', 'abbreviation': 'NORF'}
        self.row = {'game_id': '1', 'home': 'Colorado St', 'away': 'Norfolk St', 'ticker': 'KXNCAAMBGAME-26DEC01NORFCSU-CSU'}
        self.market = {'yes_sub_title': 'Colorado St.', 'rules_primary': 'If Colorado St. wins the Norfolk St. vs Colorado St. game'}
    def test_state_and_away_transform(self):
        self.assertIsNone(g.market_identity_reason(self.row, self.home, self.away, self.market))
    def test_seattle(self):
        home = {'location':'Seattle U', 'displayName':'Seattle U Redhawks', 'abbreviation':'SEA'}
        row = dict(self.row, ticker='KXNCAAMBGAME-26DEC01NORFSEA-SEA')
        market = {'yes_sub_title':'Seattle', 'rules_primary':'If Seattle wins the Norfolk St. vs Seattle game'}
        self.assertIsNone(g.market_identity_reason(row, home, self.away, market))
        self.assertEqual(g.market_identity_reason(dict(row, ticker='KXNCAAMBGAME-26DEC01SEANORF-NORF'), home, self.away, market), 'market_team_unverified')
    def test_wrong_subtitle(self):
        market = {'yes_sub_title':'Norfolk St.', 'rules_primary':'If Norfolk St. wins the Norfolk St. vs Colorado St. game'}
        self.assertEqual(g.market_identity_reason(self.row, self.home, self.away, market), 'market_team_unverified')
    def test_swapped(self):
        summary = {'header': {'id':'1', 'competitions':[{'competitors':[{'homeAway':'home','team':self.away}, {'homeAway':'away','team':self.home}]}]}}
        self.assertEqual(g.identity_reason(self.row, summary), 'swapped_identity_unverified')
    def test_rule_prefix_and_away(self):
        for rule in ['When Colorado St. wins the Norfolk St. game', 'If Colorado St. wins the Denver game', 'If Colorado St. wins the Notnorfolkstate game']:
            self.assertEqual(g.market_identity_reason(self.row, self.home, self.away, dict(self.market, rules_primary=rule)), 'market_rule_unverified')

if __name__ == '__main__': unittest.main()
