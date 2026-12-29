#!/usr/bin/env python3
import datetime as dt
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('check_delta', Path(__file__).with_name('check_delta.py'))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

class FrozenDateTime(dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 2, 4, 1, tzinfo=dt.timezone.utc)

class DeltaChecks(unittest.TestCase):
    def test_unfinished_games_leave_cumulative_unchanged(self):
        nonfinal = {'header':{'competitions':[{'status':{'type':{'completed':False}}}]}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(check, 'OUT', Path(tmp)), patch.object(check.dt, 'datetime', FrozenDateTime), patch.object(check.grader, 'get', return_value=nonfinal):
            check.main()
            self.assertTrue((Path(tmp)/'NOTES.md').exists())
            self.assertFalse((Path(tmp)/'delta.json.gz').exists())

    def test_poll_interval_enforced_before_network(self):
        class EarlyDateTime(dt.datetime):
            @classmethod
            def now(cls, tz=None): return cls(2026, 12, 2, 3, 59, tzinfo=dt.timezone.utc)
        with patch.object(check.dt, 'datetime', EarlyDateTime), patch.object(check.grader, 'get') as get:
            with self.assertRaises(RuntimeError): check.main()
            get.assert_not_called()

if __name__ == '__main__':
    unittest.main()
