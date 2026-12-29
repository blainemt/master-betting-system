import math
import unittest
from unittest.mock import patch

import analyze
import bridge as b
import verify


class AssessmentTests(unittest.TestCase):
    def test_empty_evidence_has_no_rate_or_confidence_interval(self):
        self.assertEqual(analyze.proportion(0,0),dict(k=0,n=0,rate=None,wilson95=None))

    def test_four_successes_do_not_certify_95pct_reliability(self):
        x=analyze.proportion(4,4)
        self.assertEqual(x['rate'],1)
        self.assertLess(x['wilson95'][0],.52)
        self.assertGreater(x['wilson95'][0],.50)

    def test_immutable_lock_rejects_changed_input(self):
        fake=dict(hashes={'entry.json':'original'},external_hashes={})
        with patch.object(b,'load',return_value=fake),patch.object(b,'sha',return_value='changed'):
            with self.assertRaisesRegex(RuntimeError,'Changed sealed entry'):
                b.verify()

    def test_immutable_lock_rejects_changed_forecaster(self):
        fake=dict(hashes={},external_hashes={'model.json':'original'})
        with patch.object(b,'load',return_value=fake),patch.object(b,'sha',return_value='changed'):
            with self.assertRaisesRegex(RuntimeError,'Changed model/input'):
                b.verify()

    def test_transport_failure_is_an_explicit_missing_body(self):
        self.assertIsNone(verify.body(dict(body_path=None)))


if __name__=='__main__':
    unittest.main()
