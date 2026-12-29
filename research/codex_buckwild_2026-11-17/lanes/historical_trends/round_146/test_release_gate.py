import hashlib
import unittest
from unittest.mock import patch
from release_gate import GateClosed, read_outcome_after_gate

class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.data = b'fictional selected cohort'
        self.h = hashlib.sha256(self.data).hexdigest()
        self.evidence = {k: True for k in ('source_hashes_verified', 'selection_replayed', 'pregame_times_verified', 'terms_verified', 'normal_final_or_void_evidence_verified', 'payout_source_verified')}
        self.args = dict(now='2026-12-05T20:00:00Z', study='136', frozen_hash=self.h, selection_bytes=self.data, expected_ids=['fake-A','fake-B'], statuses={'fake-A':'final','fake-B':'final'}, attestations=self.evidence)
    def call(self, **changes):
        args = dict(self.args); args.update(changes)
        return read_outcome_after_gate('/fictional/outcomes', **args)
    def test_at_boundary_passes(self):
        with patch('pathlib.Path.read_bytes', return_value=b'fictional outcome') as read:
            self.assertEqual(self.call(), b'fictional outcome'); read.assert_called_once()
    def test_before_boundary_does_not_read(self):
        with patch('pathlib.Path.read_bytes') as read:
            with self.assertRaises(GateClosed): self.call(now='2026-12-05T19:59:59Z')
            read.assert_not_called()
    def test_naive_or_malformed_time(self):
        for value in ('2026-12-05T20:00:00', 'invalid', None):
            with self.subTest(value=value), self.assertRaises(GateClosed): self.call(now=value)
    def test_nonfinal_missing_extra_and_empty(self):
        for value in ({'fake-A':'final','fake-B':'open'}, {'fake-A':'final'}, {'fake-A':'final','fake-B':'final','fake-C':'final'}, {}):
            with self.subTest(value=value), self.assertRaises(GateClosed): self.call(statuses=value)
    def test_frozen_hash_or_selection_changed(self):
        for kw in ({'frozen_hash':'a'*64}, {'frozen_hash':'not-a-hash'}, {'selection_bytes':b'modified'}):
            with self.subTest(kw=kw), self.assertRaises(GateClosed): self.call(**kw)
    def test_missing_or_truthy_nonboolean_attestation(self):
        for key in self.evidence:
            for value in (None, 'yes'):
                proof = dict(self.evidence); proof[key] = value
                with self.subTest(key=key,value=value), self.assertRaises(GateClosed): self.call(attestations=proof)
    def test_duplicate_or_empty_selection(self):
        for ids in ([],['fake-A','fake-A'],['']):
            with self.subTest(ids=ids), self.assertRaises(GateClosed): self.call(expected_ids=ids)
    def test_fabricated_assertions_can_fool_advisory_gate(self):
        # Demonstrates the trust boundary; this must never be treated as real proof.
        with patch('pathlib.Path.read_bytes', return_value=b'fictional outcome') as read:
            self.assertEqual(self.call(expected_ids=['invented'], statuses={'invented':'final'}), b'fictional outcome')
            read.assert_called_once()
    def test_wrong_study(self):
        with self.assertRaises(GateClosed): self.call(study='223')
    def test_offset_equivalence(self):
        with patch('pathlib.Path.read_bytes',return_value=b'ok'):
            self.assertEqual(self.call(now='2026-12-05T12:00:00-08:00'),b'ok')
    def test_no_outcome_read_on_any_missing_evidence(self):
        with patch('pathlib.Path.read_bytes') as read:
            with self.assertRaises(GateClosed): self.call(attestations={})
            read.assert_not_called()

if __name__ == '__main__': unittest.main()
