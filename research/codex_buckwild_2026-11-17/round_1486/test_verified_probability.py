import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import verified_probability as v


class VerifiedProbabilityTests(unittest.TestCase):
    def test_real_frozen_assets_and_synthetic_contract(self):
        predict = v.make_predictor()
        forecast = dict(game_id='123', model_id='cbb_eff_presafe_v1', paper_only=True,
                        rating_input_cutoff_et_exclusive='2026-11-26',
                        mean_home_margin=4.0, sd_home_margin=12.0)
        quote = dict(game_id='123', family='spread', yes_meaning='home_cover',
                     strike=-3.5, strike_convention='signed_home_handicap')
        self.assertTrue(0 < predict(forecast, quote) < 1)
        with self.assertRaises(ValueError):
            predict(forecast, dict(quote, strike=3.0))
        with self.assertRaises(TypeError):
            predict(forecast, quote, object())

    def test_mutated_asset_refuses_before_adapter_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / 'frozen').write_bytes(b'modified')
            with patch.object(v, 'BUILD', folder), patch.object(v, 'DIGESTS', {'frozen': '0' * 64}), \
                 patch.object(v, 'ADAPTER', folder / 'must-not-be-read'):
                with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                    v.make_predictor()

    def test_modified_adapter_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            adapter = Path(temp) / 'adapter.py'
            adapter.write_text('raise AssertionError("should not execute")')
            with patch.object(v, 'ADAPTER', adapter):
                with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                    v.make_predictor()


if __name__ == '__main__':
    unittest.main()
