import unittest
from audit import shape, reason

class AuditTest(unittest.TestCase):
    def test_shapes(self):
        self.assertEqual(shape(None,False),'missing_doc')
        self.assertEqual(shape('{'),'malformed_metadata')
        self.assertEqual(shape('{"json":"bad"}'),'malformed_extraction')
        self.assertEqual(shape('{"json":{"injury_or_rotation_notes":null}}'),'absent_or_null')
        self.assertEqual(shape('{"json":{"injury_or_rotation_notes":[]}}'),'empty')
        self.assertEqual(shape('{"json":{"injury_or_rotation_notes":["x"]}}'),'nonempty')
        self.assertEqual(shape('{"json":{"injury_or_rotation_notes":2}}'),'unsupported_scalar')
    def test_temporal_cutoffs_and_ambiguity(self):
        r={'tip':'2026-11-20T04:00:00+00:00','flag':1,'publish':'2026-11-20T03:00:00+00:00','quality':'exact','receipt':'2026-11-20T03:30:00+00:00'}
        p={'rows':[r]}
        self.assertEqual(reason(p,30),'proxy_pass')
        self.assertEqual(reason(p,90),'known_late')
        r2=dict(r,receipt='2026-11-20T03:31:00+00:00')
        self.assertEqual(reason({'rows':[r2]},30),'scrape_late')
        self.assertEqual(reason({'rows':[r,dict(r,flag=0)]},30),'ambiguous_tip_or_flag')
        self.assertEqual(reason({'rows':[dict(r,tip='2026-11-20T04:00:00')]},30),'ambiguous_tip_or_flag')
    def test_eod_conservative(self):
        r={'tip':'2026-11-20T04:00:00+00:00','flag':1,'publish':None,'quality':'date_only:2026-11-19','receipt':'2026-11-19T00:00:00+00:00'}
        self.assertEqual(reason({'rows':[r]},30),'known_late')

if __name__=='__main__':unittest.main()
