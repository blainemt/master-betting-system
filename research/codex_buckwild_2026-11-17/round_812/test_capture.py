import math, unittest
import capture

class TestCapture(unittest.TestCase):
    def setUp(self):
        self.row={'schedule_id':'1','scheduled_start':'2026-12-02T18:00:00+00:00',
          'first_half':{'bid':.54,'ask':.56,'ticker':'h'},
          'full_game':{'bid':.59,'ask':.61,'ticker':'f'}}
        self.source={'pilot':False,'errors':[],'selected':[self.row]}
    def test_formula_and_cost(self):
        row=capture.transform(self.source)[0]
        expected=1/(1+math.exp(-(math.log(.6/.4)+.25*(math.log(.55/.45)-math.log(.6/.4)))))
        self.assertAlmostEqual(row['full_p1'],expected)
        self.assertAlmostEqual(row['yes_margin_fee_proxy'],expected-.61-.07*.61*.39)
        self.assertAlmostEqual(row['no_ask'],.41)
    def test_rejections(self):
        for source in ({'pilot':True,'errors':[],'selected':[]}, {'pilot':False,'errors':['x'],'selected':[]},
                       {'pilot':False,'errors':[],'selected':[self.row,self.row]}):
            with self.assertRaises(ValueError):capture.transform(source)
        self.row['full_game']['bid']=0
        with self.assertRaises(ValueError):capture.transform(self.source)
    def test_equal_mids(self):
        self.row['first_half']['bid']=.59;self.row['first_half']['ask']=.61
        self.assertAlmostEqual(capture.transform(self.source)[0]['full_p1'],.6)

if __name__=='__main__':unittest.main()
