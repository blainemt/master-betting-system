import importlib.util
import math
from pathlib import Path
import unittest

from contract_probability import probability


FORECAST = {'mean_home_margin': 5.2, 'sd_home_margin': 12.5,
            'mean_total': 148.0, 'sd_total': 16.0}


@unittest.skip('disabled: intended cohort is not yet eligible for preparation')
class ContractProbabilityTests(unittest.TestCase):
    def test_complements_and_direction(self):
        self.assertAlmostEqual(probability(FORECAST, 'home_win') + probability(FORECAST, 'away_win'), 1)
        for threshold in (-10.5, -.5, .5, 5.5, 20.5):
            over = probability(FORECAST, 'home_margin_gt', threshold)
            under = probability(FORECAST, 'home_margin_lt', threshold)
            self.assertAlmostEqual(over + under, 1)
        self.assertGreater(probability(FORECAST, 'home_margin_gt', -.5), probability(FORECAST, 'home_margin_gt', 5.5))
        self.assertAlmostEqual(probability(FORECAST, 'total_gt', 148.5), .5 * math.erfc(.5 / 16 / math.sqrt(2)))

    def test_engine_parity_on_synthetic_inputs(self):
        path = Path(__file__).resolve().parents[2] / 'codex_manager/builds/2026-12-03_ncaab/ratings_engine.py'
        spec = importlib.util.spec_from_file_location('ratings_engine_r1574_test', path)
        import sys
        engine = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = engine
        spec.loader.exec_module(engine)
        for mean in (-12, 0, 5.2, 20):
            for threshold in (-20.5, -5.5, -.5, .5, 5.5, 20.5):
                f = dict(FORECAST, mean_home_margin=mean)
                self.assertAlmostEqual(probability(f, 'home_margin_gt', threshold), float(engine.gt_probability(mean, 12.5, threshold, no_ties=True)), places=12)
            self.assertAlmostEqual(probability(dict(FORECAST, mean_home_margin=mean), 'home_win'), float(engine.gt_probability(mean, 12.5, 0, no_ties=True)), places=12)
        for threshold in (120.5, 148.5, 170.5):
            self.assertAlmostEqual(probability(FORECAST, 'total_gt', threshold), float(engine.gt_probability(148, 16, threshold)), places=12)

    def test_invalid_contracts(self):
        for direction, strike in [('home_win', 0), ('home_margin_gt', 3), ('total_gt', float('nan')), ('unknown', 5.5)]:
            with self.assertRaises((ValueError, TypeError)):
                probability(FORECAST, direction, strike)
        with self.assertRaises(ValueError):
            probability(dict(FORECAST, sd_total=0), 'total_gt', 148.5)


class DisabledTests(unittest.TestCase):
    def test_disabled_before_reading_forecast(self):
        class ForbiddenForecast:
            def __getitem__(self, key):
                raise AssertionError('forecast was accessed')
        with self.assertRaisesRegex(RuntimeError, 'disabled'):
            probability(ForbiddenForecast(), 'home_win')


if __name__ == '__main__':
    unittest.main()
