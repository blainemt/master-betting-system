"""Release guard adversarial fixtures only. No real files or network."""
import unittest
from datetime import datetime, timedelta, timezone
from release_guard import Blocked, RELEASES, CHECKS, evaluate_fixture


class Loader:
    def __init__(self, rows): self.rows, self.calls = rows, 0
    def __call__(self):
        self.calls += 1
        return self.rows


def record(i, result='yes', status='settled'):
    return {'id': 'SYNTH-'+str(i), 'status': status, 'result': result}


def ready(): return {key: True for key in CHECKS}


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.ids = ['SYNTH-1', 'SYNTH-2']
        self.loader = Loader([record(1), record(2, 'no')])
        self.time = RELEASES['R141']

    def invoke(self, **kw):
        args = dict(study='R141', now=self.time, expected_ids=self.ids,
                    attestations=ready(), settlement_loader=self.loader)
        args.update(kw)
        return evaluate_fixture(**args)

    def test_time_seal_and_utc_equivalence(self):
        with self.assertRaises(Blocked): self.invoke(now=self.time-timedelta(microseconds=1))
        self.assertEqual(self.loader.calls, 0)
        self.assertEqual(len(self.invoke(now=self.time.astimezone(timezone.utc))), 2)
        self.assertEqual(self.loader.calls, 1)

    def test_other_study_gate(self):
        with self.assertRaises(Blocked): self.invoke(study='R138B')
        self.assertEqual(self.loader.calls, 0)
        self.invoke(study='R138B', now=RELEASES['R138B'])
        self.assertEqual(self.loader.calls, 1)

    def test_bad_clock_and_study(self):
        for value in (None, datetime(2026, 12, 4, 12), '2026-12-04'):
            with self.assertRaises(Blocked): self.invoke(now=value)
        with self.assertRaises(Blocked): self.invoke(study='unknown')
        self.assertEqual(self.loader.calls, 0)

    def test_attestations_strict(self):
        for value in (False, None, 'false', 1):
            evidence = ready(); evidence['identity'] = value
            with self.assertRaises(Blocked): self.invoke(attestations=evidence)
        evidence = ready(); del evidence['historical_depth']
        with self.assertRaises(Blocked): self.invoke(attestations=evidence)
        self.assertEqual(self.loader.calls, 0)

    def test_bad_expected_ids(self):
        for ids in ([], ['SYNTH-1', 'SYNTH-1'], ['real-market'], [None]):
            with self.assertRaises(Blocked): self.invoke(expected_ids=ids)
        self.assertEqual(self.loader.calls, 0)

    def test_incomplete_duplicate_or_extra_set(self):
        for rows in ([record(1)], [record(1), record(1)],
                     [record(1), record(2), record(3)], [{'status': 'settled'}]):
            with self.assertRaises(Blocked): self.invoke(settlement_loader=Loader(rows))

    def test_finality_and_unknown_result(self):
        for row in (record(2, status='open'), record(2, status='closed'),
                    record(2, result=None), record(2, result='pending')):
            with self.assertRaises(Blocked): self.invoke(settlement_loader=Loader([record(1), row]))

    def test_voids_retained_not_converted(self):
        rows = self.invoke(settlement_loader=Loader([record(1, 'void'), record(2, 'scalar')]))
        self.assertEqual([r['result'] for r in rows], ['void', 'scalar'])


if __name__ == '__main__': unittest.main()
