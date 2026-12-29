#!/usr/bin/env python3
"""Reformat previously published aggregate reliability; no individual outcomes."""
import csv
import hashlib
import json
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[5]
HERE = Path(__file__).resolve().parent
SOURCE = ROOT / 'research/codex_manager/builds/2026-12-03_player_overconf/reliability.csv'
BINS = {'0.70-0.75', '0.75-0.80', '0.80-0.85', '0.85-0.90'}


def load(source):
    with source.open(newline='') as fh:
        reader = csv.DictReader(fh)
        columns = reader.fieldnames
        rows = [r for r in reader if r['cohort'] == 'walk_forward_oos'
                and r['dimension'] == 'sport_market_side' and r['bin'] in BINS]
    if not rows:
        raise ValueError('No matching published cells')
    return columns, rows


def main():
    columns, rows = load(SOURCE)
    with (HERE / 'market_side_curve.csv').open('w', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    groups = defaultdict(list)
    for row in rows:
        groups[row['group']].append(row)
    selected = {g: sorted(rs, key=lambda r: r['bin']) for g, rs in groups.items()
                if len(rs) >= 3 and sum(int(r['n']) for r in rs) >= 100}
    if not selected:
        raise ValueError('No groups satisfy prespecified chart threshold')
    import plotly.graph_objects as go
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[.7, .9], y=[.7, .9], mode='lines',
                             name='Perfect calibration', line={'dash': 'dash'}))
    for group, points in sorted(selected.items()):
        fig.add_trace(go.Scatter(x=[float(r['mean_p']) for r in points],
                                 y=[float(r['hit_rate']) for r in points],
                                 text=['n='+r['n'] for r in points],
                                 mode='lines+markers+text', textposition='top center',
                                 name=group))
    fig.update_layout(title='Published historical 70–90% player-line reliability',
                      xaxis_title='Mean original probability', yaxis_title='Observed hit rate',
                      xaxis_range=[.69,.91], yaxis_range=[.45,.95])
    fig.write_html(str(HERE / 'reliability.html'), include_plotlyjs='cdn')
    (HERE / 'manifest.json').write_text(json.dumps({
        'source': str(SOURCE.relative_to(ROOT)),
        'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'rows': len(rows), 'groups': len(groups), 'chart_groups': sorted(selected),
        'cohort': 'walk_forward_oos', 'range': '[0.70,0.90)',
        'scoring': 'none; verbatim aggregate cells from published source',
    }, indent=2) + '\n')


if __name__ == '__main__':
    main()
