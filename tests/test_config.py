import os
import tempfile
import unittest
from unittest.mock import patch
import app


class Config(unittest.TestCase):
    def test_defaults_comments_and_environment_precedence(self):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.env') as f:
            f.write('# comment\n\nDIRECT_FEEDS=on\n MB_CONFIG_TEST = value=extra \ninvalid line\n=bad\n')
            f.flush()
            with patch.dict(os.environ, {'DIRECT_FEEDS': 'off'}, clear=True):
                app.load_config(f.name)
                self.assertEqual(os.environ['DIRECT_FEEDS'], 'off')
                self.assertEqual(os.environ['MB_CONFIG_TEST'], 'value=extra')
                self.assertNotIn('', os.environ)
                app.load_config(f.name + '.missing')
