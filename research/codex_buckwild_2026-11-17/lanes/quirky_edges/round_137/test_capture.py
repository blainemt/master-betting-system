import unittest
from capture import choose, fee

def m(t,s,ya,na,ys=10,ns=10):
 return {'ticker':t,'status':'active','floor_strike':s,'yes_ask_dollars':str(ya),'yes_bid_dollars':str(ya-.02),'no_ask_dollars':str(na),'no_bid_dollars':str(na-.02),'yes_ask_size_fp':ys,'no_ask_size_fp':ns}
class Selection(unittest.TestCase):
 def test_low_yes_high_no_and_stress(self):
  p,_,_=choose([m('a',100,.3,.72),m('b',110,.2,.38)])
  self.assertEqual((p['low']['ticker'],p['high']['ticker']),('a','b'))
  self.assertAlmostEqual(p['margin'],1-.3-.38-fee(.3)-fee(.38))
  self.assertLess(p['stressed_margin'],p['margin'])
 def test_missing_depth_excluded(self):
  a=m('a',100,.3,.72);a.pop('yes_ask_size_fp')
  p,_,n=choose([a,m('b',110,.2,.38)])
  self.assertIsNone(p);self.assertEqual(n,1)
 def test_equal_strike_excluded(self):
  p,_,_=choose([m('a',100,.3,.72),m('b',100,.2,.38)])
  self.assertIsNone(p)
 def test_cheapest_pair_not_first(self):
  p,_,_=choose([m('a',100,.5,.52),m('b',110,.4,.49),m('c',120,.3,.38)])
  self.assertEqual((p['low']['ticker'],p['high']['ticker']),('b','c'))
if __name__=='__main__':unittest.main()
