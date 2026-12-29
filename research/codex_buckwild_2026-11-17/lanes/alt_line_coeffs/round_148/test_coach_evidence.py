import json
import unittest
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from coach_evidence import visible_evidence

HERE = Path(__file__).resolve().parent
RECORDS = json.loads((HERE / 'coach_evidence.json').read_text())

def at(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))

class EvidenceTests(unittest.TestCase):
    def test_as_of_boundary(self):
        sample = [RECORDS[0]]
        self.assertEqual(visible_evidence(sample, at('2021-04-06T23:59:59Z')), [])
        out = visible_evidence(sample, at('2021-04-07T00:00:00Z'))
        self.assertEqual(out[0]['coach'], 'Hubert Davis')
        self.assertFalse(out[0]['historically_verified'])

    def test_future_coach_not_current_even_years_later(self):
        out = visible_evidence(RECORDS, at('2024-01-01T00:00:00Z'))
        duke = {x['coach']: x['status_in_article'] for x in out if x['team'] == 'Duke'}
        self.assertEqual(duke, {'Mike Krzyzewski': 'current_appointment', 'Jon Scheyer': 'future_appointment'})
        self.assertTrue(all(x['effective_start'] is None for x in out))

    def test_later_article_cannot_change_earlier_evidence(self):
        old = [RECORDS[0]]
        future = deepcopy(RECORDS[2]); future['article_date'] = '2022-01-01'
        self.assertEqual(visible_evidence(old, at('2021-05-01T00:00:00Z')),
                         visible_evidence(old + [future], at('2021-05-01T00:00:00Z')))

    def test_invalid_information_fails_closed(self):
        for key, value in [('article_date','20210405'), ('status_in_article','active'),
                           ('effective_start','2021-04-05'), ('receipt_verified',True),
                           ('source_url','http://example.com')]:
            bad = deepcopy(RECORDS[0]); bad[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                visible_evidence([bad], at('2023-01-01T00:00:00Z'))
        with self.assertRaises(ValueError): visible_evidence([RECORDS[0], RECORDS[0]], at('2023-01-01T00:00:00Z'))
        with self.assertRaises(ValueError): visible_evidence(RECORDS, datetime(2021, 1, 1))

if __name__ == '__main__': unittest.main()
