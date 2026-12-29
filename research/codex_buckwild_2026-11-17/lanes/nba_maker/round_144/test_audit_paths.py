import importlib.util
from pathlib import Path
import unittest

p = Path(__file__).with_name('audit_paths.py')
s = importlib.util.spec_from_file_location('audit_paths', p)
audit = importlib.util.module_from_spec(s)
s.loader.exec_module(audit)


class PathAuditTests(unittest.TestCase):
    def row(self, seconds=30, end='2026-12-01T08:00:30+00:00'):
        return {'first_end': '2026-12-01T08:00:00+00:00',
                'path': [{'seconds': seconds, 'end': end}]}

    def test_valid_and_exact_45_boundary(self):
        self.assertEqual(audit.validate_path(self.row())[0], [])
        self.assertEqual(audit.validate_path(self.row(45, '2026-12-01T08:00:45+00:00'))[0], [])

    def test_gap_and_nonpositive_and_reverse_wall(self):
        self.assertIn('gap_over_45_seconds', audit.validate_path(self.row(46, '2026-12-01T08:00:46+00:00'))[0])
        self.assertIn('nonpositive_elapsed', audit.validate_path(self.row(0))[0])
        self.assertIn('nonpositive_elapsed', audit.validate_path(self.row(1, '2026-12-01T07:59:59+00:00'))[0])

    def test_bad_or_missing_time_fails_closed(self):
        for row in (self.row(float('nan')), self.row(end='bad'), {'path': []}, self.row(end='2026-12-01T08:00:30')):
            self.assertIn('missing_or_invalid_path_time', audit.validate_path(row)[0])

if __name__ == '__main__':
    unittest.main()
