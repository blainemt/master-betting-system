import datetime as dt
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import continue_r140 as c


class ContinuationChecks(unittest.TestCase):
    def setUp(self):
        # Keep synthetic fixtures; never delete files as part of this round.
        self.root = Path(tempfile.mkdtemp(prefix='r142_synthetic_'))
        self.source = self.root / 'original'
        self.out = self.root / 'round142'
        self.source.mkdir()
        self.out.mkdir()
        self.data = {n: ('synthetic ' + n).encode() for n in c.PINS}
        for name, data in self.data.items():
            (self.source / name).write_bytes(data)
        self.patcher = patch.object(c, 'PINS', {n: hashlib.sha256(b).hexdigest() for n, b in self.data.items()})
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.day = dt.date(2026, 12, 2)
        self.calls = []

    def run_fake(self, args, check):
        self.assertTrue(check)
        self.calls.append(args)

    def launch(self, day=None, today=None, run=None):
        return c.continue_date(day or self.day, today or self.day, self.source, self.out, run or self.run_fake)

    def test_valid_exact_copies_and_order(self):
        target = self.launch()
        self.assertEqual([Path(x[1]).name for x in self.calls], ['capture.py', 'study.py'])
        for n, b in self.data.items():
            self.assertEqual((target/n).read_bytes(), b)
        self.assertEqual(self.calls[0][-1], '2026-12-02')

    def test_date_gates(self):
        for day, today in [(dt.date(2026,12,1), dt.date(2026,12,1)), (dt.date(2026,12,15), dt.date(2026,12,15)), (self.day, dt.date(2026,12,3)), (dt.date(2026,12,3), self.day)]:
            with self.subTest(day=day, today=today), self.assertRaises(ValueError):
                self.launch(day, today)
        self.assertFalse(self.calls)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_source_modified_or_missing_fails_before_reservation(self):
        (self.source/'capture.py').write_bytes(b'changed')
        with self.assertRaises(ValueError): self.launch()
        (self.source/'capture.py').write_bytes(self.data['capture.py'])
        (self.source/'study.py').rename(self.source/'renamed')
        with self.assertRaises(FileNotFoundError): self.launch()
        self.assertEqual(list(self.out.iterdir()), [])
        self.assertFalse(self.calls)

    def test_already_captured_or_reserved_date_rejected(self):
        (self.source/'capture_2026-12-02.json.gz').touch()
        with self.assertRaises(FileExistsError): self.launch()
        (self.out/'r140_2026-12-03').mkdir()
        with self.assertRaises(FileExistsError): self.launch(dt.date(2026,12,3), dt.date(2026,12,3))
        self.assertFalse(self.calls)

    def test_capture_failure_never_runs_study_and_date_remains_reserved(self):
        def fail(args, check):
            self.calls.append(args)
            raise subprocess.CalledProcessError(1, args)
        with self.assertRaises(subprocess.CalledProcessError): self.launch(run=fail)
        self.assertEqual(len(self.calls), 1)
        with self.assertRaises(FileExistsError): self.launch()

    def test_tampering_between_stages_blocks_study(self):
        def mutate(args, check):
            self.calls.append(args)
            (Path(args[1]).parent/'study.py').write_bytes(b'altered')
        with self.assertRaises(ValueError): self.launch(run=mutate)
        self.assertEqual(len(self.calls), 1)


if __name__ == '__main__':
    unittest.main()
