import importlib.util
import unittest
from pathlib import Path
p=Path(__file__).with_name('replay.py')
s=importlib.util.spec_from_file_location('replay24',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class SwitchTests(unittest.TestCase):
 def setUp(self): self.row={'model_p':.94,'ask':.8,'league':'nba','market':'PROP:player_points','side':'no'}
 def test_rollback(self):
  self.assertEqual(m.transform(self.row,False)['model_p'],.94)
  self.assertEqual(self.row['model_p'],.94)
 def test_nba_and_cap(self):
  self.assertAlmostEqual(m.transform(self.row,True)['model_p'],.13*.94+.87*.8)
  self.row['model_p']=.95
  self.assertEqual(m.transform(self.row,True)['model_p'],.8)
  self.assertFalse(m.ns['elig_v11'](dict(m.transform(self.row,True),inclusion='include')))
 def test_nhl_points_exception(self):
  self.row['league']='nhl'
  self.assertEqual(m.transform(self.row,True)['model_p'],.94)
  self.row['side']='yes'
  self.assertAlmostEqual(m.transform(self.row,True)['model_p'],.35*.94+.65*.8)
  self.row.update(side='no',model_p=.95)
  self.assertEqual(m.transform(self.row,True)['model_p'],.8)
 def test_invalid_and_other_sport(self):
  self.row['ask']=None;self.assertIsNone(m.transform(self.row,True))
  self.row.update(ask=.8,league='nfl');self.assertEqual(m.transform(self.row,True)['model_p'],.94)
if __name__=='__main__':unittest.main()
