"""Evidence-time selection only; this does not assign or predict coaches."""
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import urlparse


def visible_evidence(records, decision_at):
    if not isinstance(decision_at, datetime) or decision_at.utcoffset() is None:
        raise ValueError('decision must have a timezone')
    decision_at = decision_at.astimezone(timezone.utc)
    seen = set()
    valid = []
    for r in records:
        ident = r.get('id')
        if not isinstance(ident, str) or not ident.strip() or ident in seen:
            raise ValueError('missing or duplicate evidence ID')
        seen.add(ident)
        for key in ('team', 'coach', 'source_description'):
            if not isinstance(r.get(key), str) or not r[key].strip():
                raise ValueError('missing evidence field: ' + key)
        url = urlparse(r.get('source_url', ''))
        if url.scheme != 'https' or not url.netloc:
            raise ValueError('HTTPS source required')
        if r.get('status_in_article') not in ('current_appointment', 'future_appointment'):
            raise ValueError('unknown appointment kind')
        if r.get('effective_start') is not None or r.get('receipt_verified') is not False:
            raise ValueError('this adapter accepts only undated, unverified evidence')
        raw_date = r.get('article_date')
        if not isinstance(raw_date, str):
            raise ValueError('date-only ISO date required')
        try:
            day = date.fromisoformat(raw_date)
        except ValueError as exc:
            raise ValueError('date-only ISO date required') from exc
        if day.isoformat() != raw_date:
            raise ValueError('canonical ISO date required')
        cutoff = datetime.combine(day + timedelta(days=2), time.min, tzinfo=timezone.utc)
        if decision_at >= cutoff:
            valid.append({**r, 'assumed_not_before_utc': cutoff.isoformat(),
                          'historically_verified': False})
    return valid
