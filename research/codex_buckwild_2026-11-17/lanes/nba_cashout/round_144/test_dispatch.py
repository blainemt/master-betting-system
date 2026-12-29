#!/usr/bin/env python3
"""Fabricated, offline controls; no venue calls and no test files."""
import datetime as dt
import unittest
import types
from unittest.mock import patch, MagicMock
import dispatch

SLOT = dispatch.SLOTS['nba139_140']

class Clock:
    def __init__(self, offset=0): self.value = SLOT + dt.timedelta(seconds=offset)
    def __call__(self): return self.value
    def advance(self, seconds): self.value += dt.timedelta(seconds=seconds)

class TestDispatch(unittest.TestCase):
    def test_on_time_sequential(self):
        clock, calls = Clock(), []
        def invoke(s): calls.append(s); clock.advance(3); return 0
        rows = dispatch.run_sequence(['r139', 'r140'], SLOT, clock, invoke)
        self.assertEqual(calls, ['r139', 'r140'])
        self.assertEqual([x['expired_at_dispatch'] for x in rows], [False, False])
    def test_first_crosses_deadline(self):
        clock = Clock()
        def invoke(s): clock.advance(11 if s == 'r139' else 0); return 0
        rows = dispatch.run_sequence(['r139', 'r140'], SLOT, clock, invoke)
        self.assertFalse(rows[0]['expired_at_dispatch'])
        self.assertTrue(rows[1]['expired_at_dispatch'])
    def test_inclusive_ten_seconds(self):
        clock = Clock(10)
        rows = dispatch.run_sequence(['r140'], SLOT, clock, lambda _: 0)
        self.assertFalse(rows[0]['expired_at_dispatch'])
    def test_early_refusal(self):
        calls=[]
        with self.assertRaises(ValueError):
            dispatch.run_sequence(['r139'], SLOT, Clock(-.001), lambda x: calls.append(x))
        self.assertEqual(calls, [])
    def test_error_is_not_success(self):
        def invoke(s):
            if s == 'r140': raise RuntimeError('fabricated failure')
            return 0
        rows=dispatch.run_sequence(['r139','r140'],SLOT,Clock(),invoke)
        self.assertEqual(rows[1]['error'],'RuntimeError')
        self.assertNotIn('returncode',rows[1])
    def test_duplicate_dispatch_blocks_subprocess(self):
        fake_root = MagicMock()
        fake_log = fake_root.__truediv__.return_value
        fake_log.open.side_effect = FileExistsError
        with patch.object(dispatch, 'HERE', fake_root), \
             patch.object(dispatch, 'now', return_value=SLOT), \
             patch.object(dispatch, 'verify_sources', return_value=({}, b'roster')), \
             patch.object(dispatch.subprocess, 'run') as spawn, \
             patch.object(dispatch.sys, 'argv', ['dispatch.py', 'nba139_140']):
            with self.assertRaises(FileExistsError): dispatch.main()
            spawn.assert_not_called()
            fake_log.open.assert_called_once_with('x')
    def test_child_redirects_original_module_and_roster(self):
        fake_root = MagicMock()
        fake_dest = fake_root.__truediv__.return_value
        fake_roster = fake_dest.__truediv__.return_value
        fake_roster.exists.return_value = False
        fake_module = types.SimpleNamespace(R='original')
        seen=[]
        fake_module.main=lambda: seen.append((fake_module.R, list(dispatch.sys.argv)))
        fake_spec = MagicMock()
        old_path = list(dispatch.sys.path)
        try:
            with patch.object(dispatch, 'HERE', fake_root), \
                 patch.object(dispatch, 'verify_sources', return_value=({}, b'frozen roster')), \
                 patch.object(dispatch.importlib.util, 'spec_from_file_location', return_value=fake_spec), \
                 patch.object(dispatch.importlib.util, 'module_from_spec', return_value=fake_module), \
                 patch.object(dispatch.sys, 'argv', ['caller']):
                dispatch.child('r140')
            fake_roster.open.assert_called_once_with('xb')
            fake_roster.open.return_value.__enter__.return_value.write.assert_called_once_with(b'frozen roster')
            self.assertIs(seen[0][0], fake_dest)
            self.assertEqual(seen[0][1][-1], 'slot')
        finally:
            dispatch.sys.path[:] = old_path
    def test_first_failure_does_not_hide_second(self):
        def invoke(s):
            if s == 'r139': raise RuntimeError('fabricated failure')
            return 0
        rows=dispatch.run_sequence(['r139','r140'],SLOT,Clock(),invoke)
        self.assertEqual(rows[0]['error'],'RuntimeError')
        self.assertEqual(rows[1]['returncode'],0)

if __name__ == '__main__': unittest.main(verbosity=2)
