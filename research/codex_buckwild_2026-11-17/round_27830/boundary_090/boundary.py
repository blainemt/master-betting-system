#!/usr/bin/env python3
"""Summarize a fixed exact-probability boundary from a published extract."""
import csv
import hashlib
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path('/workspace/master-betting')
HERE = Path(__file__).resolve().parent
SOURCE = ROOT / 'research/codex_manager/builds/2026-12-03_player_overconf/oos_predictions.csv'
CURVE = ROOT / 'research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_74/market_side_curve.csv'
HASHES = {SOURCE: 'a54ce001423767741c3c68fe68867abc2a49eb14a750f6e108f32979564d4c78',
          CURVE: '4b5e52a0e7f30cca69b0aadf9f49ffab5544a78da4da2f5c662e39fc4ce514dd'}


def summarize(rows):
    groups = defaultdict(lambda: {'n': 0, 'wins': 0, 'events': set()})
    for r in rows:
        try:
            if Decimal(r['p']) != Decimal('0.90') or r['y'] not in ('0', '1'):
                continue
        except (InvalidOperation, KeyError):
            continue
        key = (r['sport'], r['market'], r['side'])
        item = groups[key]
        item['n'] += 1
        item['wins'] += int(r['y'])
        item['events'].add(r['event'])
    return [{'sport': s, 'market': m, 'side': side, 'bin': '0.90 exactly',
             'n': v['n'], 'mean_p': '0.90', 'hits': v['wins'],
             'hit_rate': v['wins'] / v['n'], 'games': len(v['events'])}
            for (s, m, side), v in sorted(groups.items())]


def main():
    for path, expected in HASHES.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise RuntimeError(f'Source hash mismatch: {path}')
    if (HERE / 'boundary.csv').exists():
        raise RuntimeError('Output already exists; refuse repeated scoring')
    with SOURCE.open(newline='') as fh:
        groups = summarize(csv.DictReader(fh))
    fields = ['sport', 'market', 'side', 'bin', 'n', 'mean_p', 'hits', 'hit_rate', 'games']
    with (HERE / 'boundary.csv').open('x', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(groups)
    result = {'status': 'scored_descriptive', 'groups': len(groups),
              'observations': sum(g['n'] for g in groups), 'hits': sum(g['hits'] for g in groups),
              'source_sha256': HASHES[SOURCE], 'curve_sha256': HASHES[CURVE],
              'inference': 'none', 'mean_p': .9 if groups else None}
    (HERE / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
