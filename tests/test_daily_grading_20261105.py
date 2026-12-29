import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.daily_real_receipts_20261105 import model_probability
from scripts import daily_settlements_20261105 as settlements


class DailyReceiptTests(unittest.TestCase):
    def test_independent_model_with_market_none_is_not_market_derived(self):
        leg = dict(probability_source='nba production selected PMF + Nov4 model-only Platt (market=None)',
                   raw_p=.82, model_p=.73, p=.73)
        self.assertEqual(model_probability(leg), .82)
        for provenance in ('market-derived fallback', '', 'book consensus'):
            self.assertIsNone(model_probability(dict(leg, probability_source=provenance)))
        self.assertIsNone(model_probability(dict(p=.99)))

    def test_singular_plural_and_order_id_dedup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            bets = root/'data/real_bets'
            bets.mkdir(parents=True)
            (bets/'legs.json').write_text(json.dumps([dict(ticker='EXACT')]))
            receipt = dict(order_id='safe3', placed_at='2026-11-04T23:31:55Z',
                           legs_file='data/real_bets/legs.json', market='COMBO', stake=2.9, tag='NOV4_SAFE3')
            (bets/'one_receipt.json').write_text(json.dumps(receipt))
            (bets/'two_receipts.json').write_text(json.dumps([receipt, dict(receipt, order_id='other')]))
            with patch.object(settlements, 'ROOT', root), patch('scripts.daily_settlements_20261103.receipts', return_value=[]):
                result = settlements.receipts()
            self.assertEqual({r['id'] for r in result}, {'safe3', 'other'})
            self.assertTrue(all(r['execution_tag']=='NOV4_SAFE3' for r in result))


if __name__ == '__main__':
    unittest.main()
