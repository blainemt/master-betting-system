import unittest
from boundary import summarize


class BoundaryTests(unittest.TestCase):
    def test_exact_decimal_and_binary_grades(self):
        def row(p, y, event):
            return {'p': p, 'y': y, 'sport': 'nhl', 'market': 'shots',
                    'side': 'NO', 'event': event}
        data = [row('0.90', '1', 'a'), row('0.9000', '0', 'a'),
                row('0.9000000001', '1', 'b'), row('0.89999', '1', 'c'),
                row('0.9', 'void', 'd')]
        groups = summarize(data)
        self.assertEqual((len(groups), groups[0]['n'], groups[0]['hits'],
                          groups[0]['games'], groups[0]['hit_rate']), (1, 2, 1, 1, .5))

    def test_empty(self):
        self.assertEqual(summarize([]), [])


if __name__ == '__main__':
    unittest.main()
