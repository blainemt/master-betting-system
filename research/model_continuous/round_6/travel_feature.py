"""Research-only pregame college travel proxy; not a forecast or custody proof."""
from datetime import datetime
from math import asin, cos, isfinite, radians, sin, sqrt

EARTH_RADIUS_KM = 6371.0088


def _time(value):
    if not isinstance(value, str):
        raise ValueError('timestamp must be an ISO string')
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('invalid timestamp') from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError('timestamp must include a timezone')
    return result


def _point(record, cutoff):
    if not isinstance(record, dict):
        raise ValueError('coordinate record required')
    for key in ('identity', 'source', 'source_sha256'):
        if not isinstance(record.get(key), str) or not record[key].strip():
            raise ValueError(f'missing {key}')
    digest = record['source_sha256']
    if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
        raise ValueError('source_sha256 must be lowercase SHA-256 hex')
    if _time(record.get('received_at')) > cutoff:
        raise ValueError('source received after forecast cutoff')
    vals = []
    for key, maximum in (('latitude', 90), ('longitude', 180)):
        v = record.get(key)
        if isinstance(v, bool) or not isinstance(v, (float, int)) or not isfinite(v) or abs(v) > maximum:
            raise ValueError(f'invalid {key}')
        vals.append(float(v))
    return tuple(vals)


def distance_km(a, b):
    lat1, lon1 = map(radians, a)
    lat2, lon2 = map(radians, b)
    h = sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(1.0, max(0.0, h))))


def travel_feature(home_campus, away_campus, venue, forecast_cutoff):
    """Return distances and signed difference; asserted receipts are not authenticated.

    Caller must verify the points' identity, source bytes, receipt timestamps, actual
    scheduled venue, and issuance independently. Never interpret missing as zero.
    """
    cutoff = _time(forecast_cutoff)
    home = _point(home_campus, cutoff)
    away = _point(away_campus, cutoff)
    site = _point(venue, cutoff)
    home_km, away_km = distance_km(home, site), distance_km(away, site)
    return {'home_km': home_km, 'away_km': away_km,
            'away_minus_home_thousand_km': (away_km-home_km)/1000}
