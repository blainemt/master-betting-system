#!/usr/bin/env python3
"""Combine published aggregate cells with the registered boundary result."""
import csv
from pathlib import Path

ROOT = Path('/workspace/master-betting')
HERE = Path(__file__).resolve().parent
SOURCE = ROOT / 'research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_74/market_side_curve.csv'
FIELDS = ['sport', 'market', 'side', 'bin', 'n', 'mean_p', 'hit_rate', 'games', 'origin']


def main():
    with SOURCE.open(newline='') as f:
        prior = list(csv.DictReader(f))
    with (HERE / 'boundary.csv').open(newline='') as f:
        boundary = list(csv.DictReader(f))
    with (HERE / 'inclusive_curve.csv').open('x', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for row in prior:
            sport, market, side = row['group'].split(':', 2)
            writer.writerow({'sport': sport, 'market': market, 'side': side,
                             'bin': row['bin'], 'n': row['n'], 'mean_p': row['mean_p'],
                             'hit_rate': row['hit_rate'], 'games': '',
                             'origin': 'published R74; [lower,upper)'})
        for row in boundary:
            writer.writerow({k: row[k] for k in FIELDS if k != 'origin'} |
                            {'origin': 'exact 0.90; R27830 boundary'})


if __name__ == '__main__':
    main()
