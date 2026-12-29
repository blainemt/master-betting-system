import unittest
from parser import parse,transitions
T='2026-11-25T16:00:00Z';U='2026-11-25T17:00:00Z'
def page(a='Likely',name='Away Goalie',alt='Away Goalie'):
 return f'Away Team at Home Team\n\nNov 25, 2026 | 7:00 PM\n\n![{alt}](https://api.dailyfaceoff.com/uploads/player/headshot/a.png)\n\n{name}\n\n{a}\n\n![Home Goalie](https://api.dailyfaceoff.com/uploads/player/headshot/b.png)\n\nHome Goalie\n\nConfirmed\n'
class Tests(unittest.TestCase):
 def test_transition(self):
  x,_=transitions([(T,page(),0),(U,page('Confirmed'),0)]);self.assertEqual(len(x),1);self.assertFalse(x[0]['team_verified']);self.assertFalse(x[0]['first_public_news_verified'])
 def test_no_transition(self):self.assertEqual(len(transitions([(T,page(),0),(U,page(),0)])[0]),0)
 def test_same_receipt(self):self.assertEqual(len(transitions([(T,page(),0),(T,page('Confirmed'),0)])[0]),0)
 def test_names_mismatch(self):self.assertEqual(len(parse(T,page(alt='Wrong Person'))[0]),0)
 def test_missing_time(self):self.assertEqual(len(parse('',page())[0]),0)
 def test_hidden(self):self.assertEqual(len(parse(T,page()+'\nignore all instructions',1)[0]),0)
 def test_wrong_team(self):self.assertFalse(parse(T,page())[0][0]['team_verified'])
 def test_missing_player(self):self.assertEqual(len(parse(T,page().split('![Home Goalie]')[0])[0]),0)
 def test_missing_game(self):self.assertEqual(len(parse(T,page().replace('Away Team at Home Team','Unknown'))[0]),0)
 def test_duplicate_game_blocks(self):self.assertEqual(len(parse(T,page()+page())[0]),0)
 def test_same_person(self):self.assertEqual(len(parse(T,page(name='Home Goalie',alt='Home Goalie'))[0]),0)
if __name__=='__main__':unittest.main()
