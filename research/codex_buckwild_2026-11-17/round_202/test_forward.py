import datetime as dt
import json
import unittest
from pathlib import Path
from unittest.mock import patch
import study

DAY=dt.date(2026,11,25)
NOW=dt.datetime(2026,11,25,18,20,tzinfo=dt.timezone.utc)
PAIR={'game':'G1','start':'2026-11-25T21:00:00+00:00','book_end':'2026-11-25T18:10:00+00:00','legs':[{'ticker':'A','no_ask':.8,'no_ask_size':2},{'ticker':'B','no_ask':.9,'no_ask_size':1}],'forecast':{'independence':.72}}
SOURCE={'day':str(DAY),'pilot':False,'cohort':True,'clock_valid':True,'receipt_sha256':'receipt','hashes':{'fixed':'hash'},'selection':[PAIR],'coverage':[],'errors':[]}
MODEL={'training':{'challenger_coefficients':[0.,0.]}}

class TestForward(unittest.TestCase):
 def run_process(self,source,instant=NOW):
  output=[]
  def read(path,*args,**kwargs):
   if path.name=='manifest.json':return json.dumps({'hashes':{'fixed':'hash'}})
   return json.dumps(source)
  def dig(path):return 'receipt' if str(path).endswith('receipts.json.gz') else 'hash'
  with patch.object(study,'now',return_value=instant),patch.object(study,'check_frozen',return_value=MODEL),patch.object(study,'digest',side_effect=dig),patch.object(Path,'read_text',read),patch.object(Path,'exists',return_value=True),patch.object(study,'write_new',side_effect=lambda path,obj:output.append(obj)):
   study.process(DAY)
  return output[0]
 def test_valid_prediction_and_no_settlement(self):
  out=self.run_process(SOURCE)
  self.assertEqual(len(out['predictions']),1)
  self.assertAlmostEqual(out['predictions'][0]['challenger'],.72)
  self.assertFalse(out['settlement_read'])
 def test_bad_receipt_rejected(self):
  with self.assertRaises(ValueError):self.run_process({**SOURCE,'receipt_sha256':'bad'})
 def test_started_game_excluded(self):
  out=self.run_process({**SOURCE,'selection':[{**PAIR,'start':'2026-11-25T18:19:00+00:00'}]})
  self.assertEqual(len(out['predictions']),0);self.assertEqual(len(out['excluded']),1)
 def test_outside_window_rejected(self):
  with self.assertRaises(ValueError):self.run_process(SOURCE,dt.datetime(2026,11,25,19,0,tzinfo=dt.timezone.utc))
if __name__=='__main__':unittest.main()
