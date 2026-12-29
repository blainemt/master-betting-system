"""Synthetic-only tests for the outcome-free quality check."""
import unittest
import pregame_audit as a

class AuditTests(unittest.TestCase):
    def test_duplicate_and_exact_boundary(self):
        legs=[dict(strike=130.5,bid=.59,ask=.61,ticker='A'),
              dict(strike=135.5,bid=.50,ask=.55,ticker='B'),
              dict(strike=140.5,bid=.59,ask=.61,ticker='C')]
        row=dict(zip(('lower','middle','upper'),legs));row['candidate']=False
        markets=[{'ticker':x,'status':'active'} for x in ('A','B','A','C')]
        r=a.audit_bracket(row,markets)
        self.assertEqual(r['duplicate_active_tickers'],['A'])
        self.assertEqual(r['exact_gap'],'0.05')
        self.assertTrue(r['candidate_mismatch'])
        self.assertTrue(r['candidate_by_exact_decimal'])

    def test_malformed_data_fails_closed(self):
        self.assertIn('error',a.audit_bracket({'lower':{}},[]))

if __name__=='__main__':unittest.main(verbosity=2)
