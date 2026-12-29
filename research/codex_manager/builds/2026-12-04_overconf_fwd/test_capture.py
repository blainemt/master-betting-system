"""No-network, synthetic fixtures only."""
import unittest
from unittest.mock import patch
from datetime import datetime, timezone, timedelta
import capture as c
import grade
T=datetime(2026,12,4,23,tzinfo=timezone.utc)
G={'id':'10','start_utc':'2026-12-05T00:00:00+00:00','state':'pre','away':'PHI','home':'ATL','name':'PHI at ATL','source':'fixture'}
F={'generated':'2026-12-04T10:00:00Z','model_version':'nba-p0-cv-selected','players':{'1':{'display':'A Player','team':'PHI','athlete_id':'7','event_id':'10','markets':{'player_points':{'pmf':[.1,.2,.3,.4]}}}}}
def market(k=2):
 return {'event_ticker':'KXNBAPTS-26DEC04PHIATL','ticker':'KXNBAPTS-26DEC04PHIATL-P-'+str(k),'status':'active','yes_sub_title':'A Player: '+str(k)+'+', 'strike_type':'greater','floor_strike':k-.5,'rules_primary':'fixture yes >= k','rules_secondary':'fixture'}
def rows(ms=None,game=None,forecast=None,issue=T,existing=()):
 with patch.object(c,'training',return_value=[{'sport':'nba','market':'player_points','side':'YES','p':.8,'y':1}]*100):
  return c.build_rows('nba','2026-12-04',game or [G],forecast or F,{'KXNBAPTS':ms or [market()]},issue,existing)
class CaptureTests(unittest.TestCase):
 def test_both_sides_and_pmf(self):
  r,_=rows();self.assertEqual([x['side'] for x in r],['YES','NO']);self.assertAlmostEqual(r[0]['p_raw'],.7);self.assertAlmostEqual(r[1]['p_raw'],.3);self.assertTrue(all(x['p_recal'] is not None for x in r))
 def test_no_probability_filter(self):
  r,_=rows([market(0),market(2),market(4)]);self.assertEqual(len(r),6);self.assertEqual(sum(x['p_recal'] is None for x in r),4)
 def test_no_price_selection(self):
  m=market();m.update(yes_ask_dollars='0.99',no_ask_dollars='0.00');r,_=rows([m]);self.assertEqual(len(r),2)
 def test_earliest_wins(self):
  first,_=rows();r,n=rows(existing={c.key(x) for x in first});self.assertEqual(r,[]);self.assertEqual(n['duplicate_exact_contract'],2)
 def test_no_main_line_invented(self):
  r,_=rows();self.assertTrue(all(x['main_line'] is None and x['main_line_observed_utc'] is None for x in r))
 def test_reject_started(self):
  with self.assertRaises(ValueError): rows(issue=T+timedelta(hours=1))
 def test_unmatched_player_counted(self):
  m=market();m['yes_sub_title']='Other Person: 2+';r,n=rows([m]);self.assertEqual(r,[]);self.assertEqual(n['unmatched_or_ambiguous_player'],1)
 def test_version_frozen(self):
  with self.assertRaises(ValueError): rows(forecast=dict(F,model_version='different'))
 def test_future_forecast_rejected(self):
  with self.assertRaises(ValueError): rows(forecast=dict(F,generated='2026-12-05T00:00:00Z'))
 def test_cold_start_has_no_recal(self):
  with patch.object(c,'training',return_value=[]):r,n=c.build_rows('nba','2026-12-04',[G],F,{'KXNBAPTS':[market()]},T)
  self.assertEqual(len(r),2);self.assertTrue(all(x['p_recal'] is None and x['recal_status']=='cold_start' for x in r));self.assertEqual(n['cold_start'],2)
 def test_utc_midnight_training_cutoff(self):
  past={'sport':'nba','market':'player_points','side':'YES','p':.7,'y':1,'issue':'2026-12-02T00:00:00Z','grade':'2026-12-03T23:59:59Z'}
  r={'capture_id':'a','sport':'nba','market':'player_points','side':'YES','p_raw':.7,'issue_utc':'2026-12-03T12:00:00Z','start_utc':'2026-12-03T13:00:00Z'}
  grades=[{'capture_id':'a','outcome':'win','graded_at_utc':'2026-12-04T00:00:00Z'}]
  with patch.object(c,'read_jsonl',return_value=[past]):
   self.assertEqual(len(c.training(T,[r],grades)),1);grades[0]['graded_at_utc']='2026-12-03T23:59:59Z';self.assertEqual(len(c.training(T,[r],grades)),2)
 def test_match_aliases(self):
  g=dict(G,away='SJ',home='NY');m=dict(market(),event_ticker='KXNBAPTS-26DEC04SJSNYK');self.assertEqual(c.event_for_market(m,[g],'2026-12-04')['id'],'10')
 def test_dedup_by_contract_not_ticker(self):
  r,_=rows([market(),dict(market(),ticker='different')]);self.assertEqual(len(r),2)
 def test_grade_requires_final_settlement_and_final_game(self):
  m={'status':'finalized','settlement_ts':'2026-12-05T03:00:00Z','result':'yes'}
  with patch.object(c,'now',return_value=T+timedelta(hours=5)):
   self.assertIsNone(grade.classify(m,'YES',False));self.assertEqual(grade.classify(m,'YES',True),'win');self.assertEqual(grade.classify(m,'NO',True),'loss');m['status']='closed';self.assertIsNone(grade.classify(m,'YES',True))
 def test_fair_settlement_not_fabricated_dnp(self):
  m={'status':'finalized','settlement_ts':'2026-12-05T03:00:00Z','result':'scalar'}
  with patch.object(c,'now',return_value=T+timedelta(hours=5)):self.assertEqual(grade.classify(m,'YES',True),'void_unclassified')
 def test_nfl_probability_is_served_side_specific(self):
  g=dict(G,id='nflid',away='CAR',home='TB');f={'generated':'2026-12-04T10:00:00Z','model_version':'nfl-p0-cv-selected','players':{'1':{'display':'A Player','team':'CAR','athlete_id':'7','event_id':'2026_12_CAR_TB','markets':{'player_receptions':{'pmf':[.1,.2,.3,.4]}}}}};m=dict(market(),event_ticker='KXNFLREC-26DEC04CARTB',ticker='x')
  with patch.object(c,'training',return_value=[]):r,_=c.build_rows('nfl','2026-12-04',[g],f,{'KXNFLREC':[m]},T)
  self.assertAlmostEqual(r[0]['p_raw'],.68);self.assertAlmostEqual(r[1]['p_raw'],.28)
if __name__=='__main__': unittest.main()
