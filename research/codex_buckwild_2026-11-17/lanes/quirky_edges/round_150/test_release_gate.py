import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import release_gate as g

class GateTests(unittest.TestCase):
    def setUp(self):
        self.now = g.RELEASE
        self.ids = ['game-A-home', 'game-A-away']
        self.rows = [dict(id=x, terminal=True, rules_authenticated=True, resolution='binary_yes') for x in self.ids]
    def check_reject(self, now=None, ids=None, rows=None):
        with self.assertRaises(g.GateError):
            g._validate(self.now if now is None else now, self.ids if ids is None else ids, self.rows if rows is None else rows)
    def test_clock_boundary(self):
        self.check_reject(now=self.now-timedelta(microseconds=1))
        self.assertTrue(g._validate(self.now, self.ids, self.rows)['ready_for_binary_review'])
        self.check_reject(now=datetime(2027,1,7,20))
    def test_expected_identifiers(self):
        for ids in ([], ['a','a'], ['a',''], ['a',' a']):
            self.check_reject(ids=ids)
    def test_complete_unique_settlements(self):
        self.check_reject(rows=self.rows[:1])
        self.check_reject(rows=self.rows+[dict(self.rows[0])])
        self.check_reject(rows=self.rows+[dict(id='extra')])
    def test_terminal_and_rules_strict(self):
        for field in ('terminal','rules_authenticated'):
            for value in (False, None, 1):
                rows = [dict(r) for r in self.rows]; rows[0][field] = value
                self.check_reject(rows=rows)
    def test_void_and_scalar_do_not_become_binary(self):
        rows = [dict(r) for r in self.rows]
        rows[0]['resolution']='void_refund'; rows[1]['resolution']='scalar'
        got = g._validate(self.now,self.ids,rows)
        self.assertEqual(got['binary'],[])
        self.assertEqual(got['void_refund'],[self.ids[0]])
        self.assertEqual(got['manual_review'],[self.ids[1]])
        self.assertFalse(got['ready_for_binary_review'])
    def test_unknown_resolution_needs_review(self):
        self.rows[1]['resolution']='unknown'
        self.assertFalse(g._validate(self.now,self.ids,self.rows)['ready_for_binary_review'])
    def test_normal_entry_real_clock(self):
        # Synthetic datetime replacement proves that the public entry reads its own clock.
        class Before(datetime):
            @classmethod
            def now(cls, tz=None): return cls.fromtimestamp((g.RELEASE-timedelta(seconds=1)).timestamp(), timezone.utc)
        with patch.object(g, 'datetime', Before):
            with self.assertRaisesRegex(g.GateError, 'embargo'): g.validate_after_release(self.ids,self.rows)
    def test_non_utc_aware_boundary(self):
        pt = timezone(timedelta(hours=-8))
        self.assertTrue(g._validate(self.now.astimezone(pt), self.ids,self.rows)['ready_for_binary_review'])

if __name__ == '__main__': unittest.main()
