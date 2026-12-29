import base64
import copy
import gzip
import hashlib
import json
from unittest.mock import patch
import datetime as dt
import unittest
import audit_fatigue as a

DATE = dt.date(2026, 12, 3)
CUTOFF = dt.datetime(2026, 12, 3, 15, tzinfo=dt.timezone.utc)


def event(eid, when, one='a', two='b', state='post', completed=True):
    return {'id': eid, 'date': when, 'status': {'type': {'state': state, 'completed': completed}},
            'competitions': [{'competitors': [
                {'team': {'id': one, 'displayName': 'Alpha'}},
                {'team': {'id': two, 'displayName': 'Beta'}}]}]}


def inputs():
    target = [event('target', '2026-12-03T23:00:00Z', state='pre', completed=False)]
    previous = [event('prior', '2026-12-02T23:00:00Z', 'a', 'c')]
    selected = [{'schedule_id': 'target', 'prior_team_ids': ['a'],
                 'lower': {'team': 'alpha'}, 'spread_team_prior': True}]
    return target, previous, selected


def check(data):
    return a.audit(*data, DATE, CUTOFF)


class AuditTest(unittest.TestCase):
    def test_matching_asymmetric_feature(self):
        self.assertEqual(check(inputs())['feature_locally_matched'], 1)

    def test_duplicate_prior_event_is_unresolved(self):
        d = inputs(); d[1].append(copy.deepcopy(d[1][0])); out = check(d)
        self.assertEqual(out['duplicate_prior_ids'], 1)
        self.assertEqual(out['feature_mismatch_or_unresolved'], 1)
        self.assertEqual(out['systemic_prior_uncertainty'], 1)

    def test_other_malformed_event_disqualifies_clean_claim(self):
        d = inputs(); d[1].append(event('bad', '2026-12-02T23:00:00Z', 'x', None))
        out = check(d)
        self.assertEqual(out['prior_bad_teams'], 1)
        self.assertEqual(out['locally_matched_but_slate_unverifiable'], 1)

    def test_duplicate_team_id(self):
        d = inputs(); d[1][0]['competitions'][0]['competitors'][1]['team']['id'] = 'a'
        self.assertEqual(check(d)['prior_bad_teams'], 1)

    def test_ambiguous_completion(self):
        d = inputs(); d[1][0]['status']['type']['completed'] = False
        self.assertEqual(check(d)['prior_ambiguous_completion'], 1)

    def test_missing_completion(self):
        d = inputs(); del d[1][0]['status']['type']['completed']
        self.assertEqual(check(d)['prior_ambiguous_completion'], 1)

    def test_nonfinal_prior_not_used(self):
        d = inputs(); d[1][0]['status']['type'] = {'state': 'in', 'completed': False}
        self.assertEqual(check(d)['feature_mismatch_or_unresolved'], 1)

    def test_wrong_recorded_feature(self):
        d = inputs(); d[2][0]['prior_team_ids'] = ['b']
        self.assertEqual(check(d)['feature_mismatch_or_unresolved'], 1)

    def test_wrong_spread_flag(self):
        d = inputs(); d[2][0]['spread_team_prior'] = False
        self.assertEqual(check(d)['spread_sign_mismatch'], 1)

    def test_missing_target_team_id(self):
        d = inputs(); del d[0][0]['competitions'][0]['competitors'][1]['team']['id']
        self.assertEqual(check(d)['selected_unverifiable'], 1)

    def test_wrong_date_and_future_prior_do_not_count(self):
        d = inputs(); d[1][0]['date'] = '2026-12-03T16:00:00Z'
        self.assertEqual(check(d)['feature_mismatch_or_unresolved'], 1)

    def test_gate_boundary_and_confirmation(self):
        with self.assertRaises(PermissionError):
            a.gate(a.NOT_BEFORE - dt.timedelta(microseconds=1), True)
        with self.assertRaises(PermissionError):
            a.gate(a.NOT_BEFORE, False)
        a.gate(a.NOT_BEFORE, True)

    def test_run_gates_before_any_file_read(self):
        with self.assertRaises(PermissionError):
            a.run('/does/not/exist', '/does/not/exist', False)

    def test_synthetic_receipt_and_hash_mismatch(self):
        target, previous, selected = inputs()
        def read(day, rows):
            raw = json.dumps({'events': rows}).encode()
            return {'url': 'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates=' + day,
                    'status': 200, 'body_b64': base64.b64encode(raw).decode(),
                    'sha256': hashlib.sha256(raw).hexdigest()}
        receipt = {'reads': [read('20261203', target), read('20261202', previous), {'end': CUTOFF.isoformat()}]}
        receipt_bytes = gzip.compress(json.dumps(receipt).encode())
        cohort = {'date': '2026-12-03', 'pilot_excluded': False, 'selected': selected,
                  'receipt_sha256': hashlib.sha256(receipt_bytes).hexdigest()}
        blobs = {'fictional-cohort': json.dumps(cohort).encode(), 'fictional-receipt': receipt_bytes}
        def fake_read(path):
            return blobs[str(path)]
        with patch.object(a, 'gate'), patch.object(a.Path, 'read_bytes', fake_read):
            result = a.run('fictional-cohort', 'fictional-receipt', True)
            self.assertEqual(result['counts']['feature_locally_matched'], 1)
            blobs['fictional-receipt'] += b'x'
            with self.assertRaisesRegex(ValueError, 'receipt hash mismatch'):
                a.run('fictional-cohort', 'fictional-receipt', True)

    def test_response_digest_and_source_validation(self):
        raw = b'{"events": []}'
        read = {'url': 'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates=20261203',
                'status': 200, 'body_b64': base64.b64encode(raw).decode(), 'sha256': hashlib.sha256(raw).hexdigest()}
        self.assertEqual(a.unpack_read(read, DATE), [])
        read['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            a.unpack_read(read, DATE)


if __name__ == '__main__':
    unittest.main()
