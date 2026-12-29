"""Offline cached scarcity and gap sensitivity; never changes admission constants."""
import json
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from engine import parlay_rules, placeable

ROOT = Path(__file__).resolve().parents[2]


def numeric(row, cap):
    r = placeable.fields(row)
    p, a = r['p_model'], r['ask']
    return (parlay_rules._number(p) and .89 <= p <= 1
            and parlay_rules._number(a) and 0 < a <= .90 and p-a <= cap+1e-12)


def hypothetical_admit(row, cap):
    """Remove only the existing gap rejection, then apply the hypothetical cap."""
    r = placeable.fields(row)
    _, reasons = parlay_rules.admit(r)
    other = [x for x in reasons if not x.startswith('Model % exceeds Kalshi ask by > ')]
    return numeric(r, cap) and not other


def summarize(rows):
    rows = [placeable.fields(r) for r in rows]
    priced = [r for r in rows if parlay_rules._number(r['ask']) and 0 < r['ask'] <= .90
              and parlay_rules._number(r['p_model']) and 0 <= r['p_model'] <= 1]
    best = max(priced, key=lambda r: r['p_model'], default=None)
    return dict(n=len(rows), ask_le90_n=len(priced),
                model_ge89_n=sum(parlay_rules._number(r['p_model']) and .89 <= r['p_model'] <= 1 for r in rows),
                max_model_at_ask_le90=best['p_model'] if best else None,
                max_row=best,
                calibration_counts=dict(Counter(r.get('calibration') for r in rows)),
                sensitivity={str(cap): dict(numeric=sum(numeric(r, cap) for r in rows),
                    all_leg_gates=sum(hypothetical_admit(r, cap) for r in rows)) for cap in (.15, .20)})


def build(rows):
    groups = dict(all=rows,
        nba_prop_yes=[r for r in rows if r.get('league') == 'nba' and r.get('player') and r.get('contract_side', 'yes') == 'yes' and r.get('selection') == 'over'],
        nhl_prop_under=[r for r in rows if r.get('league') == 'nhl' and r.get('player') and r.get('selection') == 'under'],
        nhl_points_under=[r for r in rows if r.get('league') == 'nhl' and r.get('market') == 'PROP:player_points' and r.get('selection') == 'under'])
    return dict(status='NOT-READY', cohorts={k:summarize(v) for k,v in groups.items()},
                added_numeric_rows=[r for r in rows if numeric(r,.20) and not numeric(r,.15)],
                added_full_rows=[r for r in rows if hypothetical_admit(r,.20) and not hypothetical_admit(r,.15)])


def main():
    baseline = json.loads((ROOT/'research/cal89/placeable_2026-10-28.json').read_text())
    captured = []
    original = placeable.select
    def collect(rows):
        captured.extend(rows)
        return original(rows)
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as c, sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro', uri=True) as s:
        c.row_factory = s.row_factory = sqlite3.Row
        c.execute('BEGIN'); s.execute('BEGIN')
        with patch.object(placeable, 'select', collect):
            board = placeable.build(c, s, baseline['date'], datetime.fromisoformat(baseline['generated_at']))
    report = build(captured)
    report.update(as_of=baseline['generated_at'], source='Read-only cached reconstruction at archived board time; current local model artifacts, not an immutable historical model replay.',
        baseline_counts=baseline['counts'], reconstructed_counts=board['counts'],
        rows=captured)
    (ROOT/'research/cal89/w8_scarcity.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('rows','added_numeric_rows','added_full_rows')}, indent=2))


if __name__ == '__main__':
    main()
