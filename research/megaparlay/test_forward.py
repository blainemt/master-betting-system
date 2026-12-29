from copy import deepcopy
import unittest

from research.megaparlay.forward import seal
from research.megaparlay.test_megaparlay import ASOF, leg


class ForwardTest(unittest.TestCase):
    def test_same_game_comparison_is_paper_only_and_never_copies_outcomes(self):
        a = dict(leg(1, 0), p=.96, price=.92, result='win', y=1)
        b = dict(leg(2, 0), p=.94, price=.86, result='loss', y=0)
        rows, rejected, n = seal([a, b], ASOF, '2026-11-05')
        self.assertEqual(n, 2)
        self.assertEqual(len(rows), 2)
        self.assertEqual({r['policy']: r['ticker'] for r in rows},
                         {'maximum_probability': a['ticker'], 'maximum_log_edge': b['ticker']})
        for r in rows:
            self.assertFalse(r['certified'])
            self.assertEqual(r['stake_dollars'], 0)
            self.assertIsNone(r['result'])
            self.assertNotIn('y', r)
        changed = deepcopy([a, b])
        for r in changed:
            r.update(y=1-r['y'], result='opposite')
        self.assertEqual(seal(changed, ASOF, '2026-11-05')[0], rows)

    def test_future_or_stale_quote_cannot_be_sealed(self):
        a = dict(leg(1), captured_at='2026-11-05T18:01:00Z')
        rows, rejected, _ = seal([a], ASOF, '2026-11-05')
        self.assertEqual(rows, [])
        self.assertEqual(rejected['stale_or_future_quote'], 1)


if __name__ == '__main__':
    unittest.main()
