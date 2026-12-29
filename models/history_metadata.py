"""Observed same-season appearances; never infer rookie status from a small count."""
import request_data
from datetime import date
from functools import lru_cache
from pathlib import Path

FIELDS = ('history_n', 'sample_size', 'rookie', 'history_status', 'history_source',
          'history_asof', 'history_season')


def from_rows(rows, event_date, source):
    cutoff = date.fromisoformat(event_date[:10])
    year = cutoff.year - (cutoff.month < 8)
    start = f'{year}-08-01'
    games = {str(r['gid']) for r in rows
             if r.get('gid') is not None and start <= r.get('date', '') < cutoff.isoformat()}
    # No observed appearance is not proof of zero games or of rookie status.
    n = len(games) or None
    return dict(history_n=n, sample_size=n, rookie=None,
                history_status='observed' if n is not None else 'unknown',
                history_source=source, history_asof=cutoff.isoformat(),
                history_season=f'{year}-{year+1}')


@lru_cache(maxsize=1)
def _nba_rows(signature):
    from models import nba
    from models.harness import norm_name
    by = {}
    for row in nba.load():
        by.setdefault(norm_name(row['name']), []).append(row)
    return by


def for_leg(leg):
    """Read local NBA boxes only. Other leagues await verified appearance adapters."""
    from models.harness import norm_name
    cutoff = (leg.get('start_utc') or '')[:10]
    if not cutoff:
        return dict.fromkeys(FIELDS) | {'history_status': 'unknown'}
    rows = []
    source = None
    if leg.get('league') == 'nba' and leg.get('player'):
        root = Path(__file__).resolve().parents[1] / 'data/raw/nba_box'
        signature = request_data.once(('history_signature', str(root)), lambda: tuple(
            (str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in sorted(root.glob('*.json'))))
        rows = _nba_rows(signature).get(norm_name(leg['player']), [])
        source = 'local:data/raw/nba_box; positive-minutes; distinct-game observed count'
    return from_rows(rows, cutoff, source)


def snapshot(leg):
    """Preserve captured evidence; fill absent metadata from local appearances."""
    import json
    captured = leg.get('entry_snapshot_json') or {}
    if isinstance(captured, str):
        try:
            captured = json.loads(captured)
        except (ValueError, TypeError):
            captured = {}
    if not isinstance(captured, dict):
        captured = {}
    existing = {k: leg[k] if k in leg else captured[k]
                for k in FIELDS if k in leg or k in captured}
    history = for_leg(leg) if not all(k in existing for k in FIELDS) else {}
    history.update(existing)
    # Explicit known status is preserved; a low appearance count proves nothing.
    history.setdefault('rookie', None)
    return history


def annotate(leg):
    return dict(leg, **snapshot(leg))
