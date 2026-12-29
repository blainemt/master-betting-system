"""Fail-closed historical context joins. No inferred starting QB or weather."""
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')


def instant(value):
    d=datetime.fromisoformat(value.replace('Z','+00:00'))
    if d.tzinfo is None:raise ValueError('timezone required')
    return d.astimezone(timezone.utc)


def context_asof(records,event_id,cutoff,start_utc,kind):
    """Return latest verifiable announcement/forecast/line available by quote.

    Both source issue and archived receipt must be <= quote time, itself pregame.
    Observed/reanalysis weather and closing-only game lines never pass.
    """
    cutoff=instant(cutoff);start=instant(start_utc)
    if cutoff>=start:raise ValueError('pregame cutoff required')
    if kind not in ('starting_qb','weather_forecast','team_total'):raise ValueError('unknown context kind')
    found=[]
    for r in records:
        if str(r.get('event_id'))!=str(event_id) or r.get('kind')!=kind:continue
        try:
            issued=instant(r['issued_at']);received=instant(r['fetched_at'])
            if issued>received or received>cutoff or issued>=start or not r.get('source_receipt'):continue
            if kind=='weather_forecast' and (r.get('weather_kind')!='forecast' or instant(r['valid_at'])!=start):continue
            if kind=='starting_qb' and (r.get('confirmed') is not True or not r.get('player_id')):continue
            if kind=='team_total' and (r.get('timing_certified') is not True or r.get('close_only') is True):continue
            found.append((received,issued,r))
        except (KeyError,TypeError,ValueError,AttributeError):continue
    return max(found,key=lambda x:(x[0],x[1]))[2] if found else None


def implied_team_totals(total,home_spread):
    """Home handicap: home -7 with total45 implies home26, away19."""
    import math
    total,home_spread=float(total),float(home_spread)
    if not math.isfinite(total) or not math.isfinite(home_spread) or total<abs(home_spread):
        raise ValueError('valid spread and total required')
    return {'home':(total-home_spread)/2,'away':(total+home_spread)/2}
