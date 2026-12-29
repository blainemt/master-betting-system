#!/usr/bin/env python3
"""R139 exposed quote-only diagnostic; never reads outcomes or live feeds."""
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'round_139' / 'capture.json'
OUT = Path(__file__).with_name('price_ceiling.json')

def cost(prices):
    return sum(p + .07*p*(1-p) for p in prices)

def summarize(rows):
    result = {}
    for family, group in rows.items():
        item = {'pairs': len(group), 'games': len({x[0] for x in group})}
        for label, index in [('base', 1), ('plus_one_cent_each', 2)]:
            positive = [x for x in group if x[index] > 1e-10]
            values = [x[index] for x in positive]
            item[label] = {
                'positive_pairs': len(positive),
                'nonpositive_pairs': len(group)-len(positive),
                'games_with_positive_pair': len({x[0] for x in positive}),
                'minimum_positive_threshold': min(values) if values else None,
                'maximum_positive_threshold': max(values) if values else None,
                'mean_positive_threshold': sum(values)/len(values) if values else None,
            }
        result[family] = item
    return result

def main():
    data = json.loads(SOURCE.read_text())
    rows = defaultdict(list)
    discrepancy = 0.0
    for pair in data['pairs']:
        a = pair['B']['asks']
        assert len(a) == 2 and all(isinstance(p, (float, int)) and 0 < p <= .99 for p in a)
        base, stress = 1-cost(a), 1-cost([p+.01 for p in a])
        discrepancy = max(discrepancy, abs(base-pair['B']['margin']), abs(stress-pair['B']['stress_margin']))
        rows[pair['family']].append((pair['game_id'], base, stress))
    assert discrepancy < 1e-9
    result = {'source': str(SOURCE.relative_to(ROOT)), 'max_saved_margin_discrepancy': discrepancy,
              'positivity_tolerance_dollars': 1e-10, 'summary': summarize(rows)}
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    print(json.dumps(result, indent=2, sort_keys=True))

if __name__ == '__main__':
    main()
