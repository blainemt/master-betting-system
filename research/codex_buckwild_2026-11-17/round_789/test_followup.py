import unittest
import capture_followup as c

def market(k,subtitle,kind='greater',cap=None):
 return {'ticker':f'KXNCAAMBTOTAL-26DEC02AB-{k}','event_ticker':'KXNCAAMBTOTAL-26DEC02AB','status':'active','yes_sub_title':subtitle,'floor_strike':k,'cap_strike':cap,'strike_type':kind,'yes_bid_dollars':'.4','yes_ask_dollars':'.5'}
class Tests(unittest.TestCase):
 def test_native_and_reject_ambiguous(self):
  e={'event_ticker':'KXNCAAMBTOTAL-26DEC02AB','markets':[market(127.5,'Over 127.5 points'),market(128.5,'Under 128.5 points'),market(129.5,'Over 129.5 points','less'),market(130.5,'Over 130.5 points','greater',140)]}
  self.assertEqual([r['strike'] for r in c.ladder(e)],[127.5])
 def test_label_strike_mismatch(self):
  e={'event_ticker':'KXNCAAMBTOTAL-26DEC02AB','markets':[market(127.5,'Over 128.5 points')]}
  self.assertEqual(c.ladder(e),[])
if __name__=='__main__':unittest.main()
