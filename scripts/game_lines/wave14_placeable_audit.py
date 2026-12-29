"""Reproducible offline W2 audit; does not refresh quotes or write databases."""
import hashlib
import json
import socket
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from engine import parlay_rules, placeable
from scripts.game_lines.placeable_audit import connect

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'research/loop_runs/confident_picks_wave14_2026-10-28'


def summarize(rows):
    selection = placeable.select(rows)
    numeric = []
    for row in rows:
        r = placeable.fields(row)
        p, ask = r['p_model'], r['ask']
        if (parlay_rules._number(p) and .89 <= p <= 1
                and parlay_rules._number(ask) and 0 < ask <= .90
                and p - ask <= parlay_rules.MAX_MODEL_ASK_GAP + 1e-12):
            ok, reasons = parlay_rules.admit(r)
            keys = ('event_id', 'league', 'market', 'player', 'selection', 'line',
                    'kalshi_ticker', 'contract_side', 'candidate_source', 'shown_at',
                    'p_model', 'ask', 'pregame_starter', 'in_lineup')
            numeric.append(dict({k: r.get(k) for k in keys}, admitted=ok, rejection_reasons=reasons))
    affordable = [placeable.fields(r) for r in rows
                  if parlay_rules._number(placeable.fields(r)['ask'])
                  and 0 < placeable.fields(r)['ask'] <= .90]
    return dict(counts=selection['counts'], side_cohorts=selection['side_cohorts'],
                excluded=selection['excluded'], numeric_rows=numeric,
                max_model_at_ask90=max((r['p_model'] for r in affordable), default=None))


def build(now=None):
    now = now or datetime.now(timezone.utc)
    report = dict(captured_at=now.isoformat(),
                  method='Offline read-only database transactions; current cached model artifacts. Future PT-day events only. Candidate observations can overlap across sources; no claim of unique executable contracts or current quote freshness. Exact captured asks only. No network, orders, or gate changes.',
                  rules_sha256=hashlib.sha256((ROOT / 'engine/parlay_rules.py').read_bytes()).hexdigest(),
                  dates={})
    # Make accidental network use fail closed, including model helper calls.
    with patch.object(socket.socket, 'connect', side_effect=RuntimeError('Offline audit: network prohibited')):
        c, snapshots = connect('master.db'), connect('snapshots.db')
        try:
            for date in ('2026-10-28', '2026-10-29'):
                captured = []
                original = placeable.select
                def capture(rows):
                    captured.extend(rows)
                    return original(rows)
                with patch.object(placeable, 'select', side_effect=capture):
                    board = placeable.build(c, snapshots, date, now)
                groups = {
                    'all': captured,
                    'game_lines': [r for r in captured if not r.get('player')],
                    'nba_yes_props': [r for r in captured if r.get('league') == 'nba' and r.get('player') and r.get('selection') == 'over'],
                    'nba_under_props': [r for r in captured if r.get('league') == 'nba' and r.get('player') and r.get('selection') == 'under'],
                    'nhl_points_under': [r for r in captured if r.get('league') == 'nhl' and r.get('market') == 'PROP:player_points' and r.get('selection') == 'under'],
                }
                report['dates'][date] = dict(groups={k: summarize(v) for k, v in groups.items()},
                    cohorts=board['cohorts'], source_cohorts=board['source_cohorts'],
                    model_excluded=board['model_excluded'], model_excluded_cohorts=board['model_excluded_cohorts'])
        finally:
            c.close()
            snapshots.close()
    return report


if __name__ == '__main__':
    report = build()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'W2_placeable_expansion_audit.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({d: {g: r['counts'] for g, r in v['groups'].items()} for d, v in report['dates'].items()}, indent=2))
