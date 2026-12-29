"""Release policy for the NHL missing split-TOI repair (Wave E).

Only new daily builds dated 2026-10-31 onward use repaired features. Existing
payloads/lists are never rewritten. Retained incumbent distributions also let
the runtime kill switch take effect immediately without rebuilding a payload.
"""
import os

LIVE_FROM = '2026-10-31'
PROMOTED = True


def enabled(slate_date):
    return bool(PROMOTED and slate_date and str(slate_date)[:10] >= LIVE_FROM
                and os.environ.get('NHL_SPLIT_TOI_FALLBACK', '1') != '0')


def prediction_view(league, slate_date, data):
    """Select saved incumbent distributions without mutating runtime caches."""
    if league != 'nhl' or enabled(slate_date):
        return data
    players = data.get('players', {})
    if not any(m.get('split_toi_repaired') for p in players.values()
               for m in p.get('markets', {}).values()):
        return data
    return dict(data, players={name: dict(p, markets={
        key: m['model_incumbent'] if m.get('split_toi_repaired') and m.get('model_incumbent') else m
        for key, m in p.get('markets', {}).items()}) for name, p in players.items()})
